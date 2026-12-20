"""Real HTTP/session/Native fallback delta; run on the official app fixture runtime."""
import pytest
from dataclasses import replace
from test_web import app_uji, klien, login, _jadi_super
from app.timbangan.routes import master
from app.timbangan.pengaturan.presentation import controllers, sistem

@pytest.fixture
def system_readers(monkeypatch):
    async def identity(db):
        return [dict(nama="Nama perusahaan", nilai="Perusahaan Sintetis", env="Pengaturan PadiFlow → Data perusahaan", arti="Berlaku saat dokumen dibuat kembali.")]
    async def version():
        return dict(versi="115", komit="synthetic", revisi="old", head="new", keadaan="tertinggal")
    monkeypatch.setattr(master, "_parameter_bukti", identity)
    monkeypatch.setattr(sistem.versi, "info", version)

@pytest.mark.parametrize("who,is_admin", [("budi",False),("wahid",True)])
async def test_system_http_matches_native_visibility(klien,system_readers,monkeypatch,who,is_admin):
    monkeypatch.setenv("TERAFLOW_REACT_PENGATURAN","0")
    monkeypatch.setattr(master,"tsettings",replace(master.tsettings,secret_key="synthetic-secret-never-browser"))
    await login(klien,who)
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem")
    assert response.status_code==200
    body=response.json()
    assert response.headers["cache-control"]=="no-store"
    assert body["bukti"][0]["nilai"]=="Perusahaan Sintetis"
    assert (body["sesi"] is not None)==is_admin
    assert (body["skema"] is not None)==is_admin
    assert "synthetic-secret-never-browser" not in response.text
    assert ("TIMBANGAN_SECRET_KEY" in response.text)==is_admin
    native=await klien.get("/timbangan/pengaturan?bagian=sistem&mode=native")
    assert native.status_code==200 and "Perusahaan Sintetis" in native.text
    assert ("Kunci penanda sesi" in native.text)==is_admin
    assert ("skema-tertinggal" in native.text)==is_admin

async def test_system_scope_and_query_fail_before_read(klien,system_readers,monkeypatch):
    await login(klien)
    async def forbidden(db):raise AssertionError("must reject before reading")
    monkeypatch.setattr(master,"_parameter_bukti",forbidden)
    assert (await klien.get("/timbangan/api/v1/pengaturan/sistem",headers={"X-TeraFlow-Scope":"another-company"})).status_code==409
    assert (await klien.get("/timbangan/api/v1/pengaturan/sistem?perusahaan=other")).status_code==422

@pytest.mark.parametrize("change",["identity","role"])
async def test_system_revalidates_actor_after_read(klien,system_readers,monkeypatch,change):
    await login(klien,"wahid")
    original=sistem.butuh_akun
    async def changed(request):
        account=await original(request)
        class DifferentActor:
            id=account.id+10000 if change=="identity" else account.id
            role=account.role if change=="identity" else account.role+"-changed"
        return DifferentActor()
    monkeypatch.setattr(sistem,"butuh_akun",changed)
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem")
    assert response.status_code==409 and "sesi" not in response.json()

async def test_system_shell_retains_native_override_and_messages(klien,system_readers,monkeypatch,tmp_path):
    await login(klien)
    index=tmp_path/"index.html"
    index.write_text('<html><head><title>Partai kecil · TeraFlow</title></head><body><h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p><a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a></body></html>')
    monkeypatch.setattr(controllers,"DIST",tmp_path)
    monkeypatch.setenv("TERAFLOW_REACT_PENGATURAN","1")
    response=await klien.get("/timbangan/pengaturan?bagian=sistem")
    assert response.status_code==200
    assert response.headers["X-TeraFlow-Frontend"]=="react-pengaturan-v1"
    assert "bagian=sistem&amp;mode=native" in response.text
    for query in ("bagian=sistem&mode=native","bagian=sistem&ok=SINTETIS","bagian=sistem&err=SINTETIS"):
        response=await klien.get("/timbangan/pengaturan?"+query)
        assert response.status_code==200 and "X-TeraFlow-Frontend" not in response.headers
        assert "Identitas pada bukti timbang" in response.text

async def test_system_unauthenticated_uses_existing_json_session_error(klien):
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem",follow_redirects=False)
    assert response.status_code==401
    assert response.json()["code"]=="SESSION_EXPIRED"
    assert response.headers["cache-control"]=="no-store"

@pytest.mark.parametrize("failure",["database","identity"])
async def test_system_read_failure_never_returns_partial_data(klien,system_readers,monkeypatch,failure):
    from sqlalchemy.exc import SQLAlchemyError
    await login(klien,"wahid")
    async def unavailable(db):
        if failure=="database":raise SQLAlchemyError("synthetic database detail must not reach UI")
        raise ValueError("synthetic missing company identity must not reach UI")
    monkeypatch.setattr(master,"_parameter_bukti",unavailable)
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem")
    assert response.status_code==503
    assert response.json()["code"]=="READ_UNAVAILABLE"
    assert "synthetic" not in response.text and "sesi" not in response.json()

async def test_system_revocation_during_read_wins(klien,system_readers,monkeypatch):
    from app.timbangan.security import ButuhLogin
    await login(klien,"wahid")
    async def expired(request):raise ButuhLogin()
    monkeypatch.setattr(sistem,"butuh_akun",expired)
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem",follow_redirects=False)
    assert response.status_code==401 and response.json()["code"]=="SESSION_EXPIRED"
    assert "sesi" not in response.json()

async def test_super_admin_badge_is_server_owned(klien,app_uji,system_readers):
    await _jadi_super(app_uji,"miftah");await login(klien,"miftah")
    body=(await klien.get("/timbangan/api/v1/pengaturan/sistem")).json()
    assert body["boleh_ubah_operasional"] is True and body["sesi"] is not None

@pytest.mark.parametrize("company",["Perusahaan Sintetis A","Perusahaan Sintetis B"])
async def test_system_uses_same_saved_identity_as_native(klien,company,monkeypatch):
    import json
    from sqlalchemy import text
    from app import database
    from hmu_dokumen.perusahaan import KUNCI
    monkeypatch.setenv("TERAFLOW_REACT_PENGATURAN","0")
    fields=dict(nama=company,alamat="Alamat sintetis",telepon="",email="",website="")
    async with database.SessionLocal() as db:
        await db.execute(text("INSERT INTO setelan_pabrik (kunci,nilai) VALUES (:k,:v)"),dict(k=KUNCI,v=json.dumps(fields)))
        await db.commit()
    await login(klien)
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem")
    assert response.status_code==200
    assert [p["nilai"] for p in response.json()["bukti"]]==list(fields.values())
    native=await klien.get("/timbangan/pengaturan?bagian=sistem&mode=native")
    assert company in native.text and "Alamat sintetis" in native.text

async def test_system_access_denied_during_read_stays_json(klien,system_readers,monkeypatch):
    from app.timbangan.security import AksesDitolak
    await login(klien,"wahid")
    async def denied(request):raise AksesDitolak("Akses sintetis dicabut")
    monkeypatch.setattr(sistem,"butuh_akun",denied)
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem",follow_redirects=False)
    assert response.status_code==403 and response.json()["code"]=="ACCESS_DENIED"
    assert "sesi" not in response.json()

async def test_system_scope_change_after_read_is_rejected(klien,system_readers,monkeypatch):
    await login(klien)
    original=sistem.scope;calls=[]
    def scope(request,actor):
        calls.append(1)
        return original(request,actor) if len(calls)==1 else "changed-after-read"
    monkeypatch.setattr(sistem,"scope",scope)
    response=await klien.get("/timbangan/api/v1/pengaturan/sistem")
    assert response.status_code==409 and "sesi" not in response.json()
