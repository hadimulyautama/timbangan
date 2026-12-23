"""Delta HTTP on the existing isolated app fixture; no peer/device writes."""
import pytest
from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError
from test_web import app_uji, klien, login, _jadi_super
from app import database
from app.timbangan.models import TimbanganAudit, TimbanganConfig
from app.timbangan.routes import master
from app.timbangan.pengaturan.presentation import controllers, operasional
from app.timbangan.pengaturan.business.operasional import KEYS

API="/timbangan/api/v1/pengaturan/operasional"

@pytest.mark.parametrize("who,super_admin",[("budi",False),("wahid",False),("miftah",True)])
async def test_projection_equals_canonical_native_reader(klien,app_uji,who,super_admin):
    if super_admin:await _jadi_super(app_uji,who)
    await login(klien,who)
    async with database.SessionLocal() as db:
        db.add(TimbanganConfig(kunci="jam_kunci_otomatis",nilai="48"));await db.commit()
    response=await klien.get(API)
    assert response.status_code==200 and response.headers["cache-control"]=="no-store"
    body=response.json()
    async with database.SessionLocal() as db:rows=await master._parameter_alat(db)
    assert [p["kunci"] for p in body["parameter"]]==list(KEYS)
    assert body["boleh_ubah"] is super_admin
    for got,canonical in zip(body["parameter"],rows):
        assert {k:got[k] for k in ("kunci","nama","satuan","arti","env","asal","nilai")}=={k:canonical[k] for k in ("kunci","nama","satuan","arti","env","asal","nilai")}
        for key in ("angka","bawaan","batas"):assert got[key]==(canonical[key] if super_admin else None)
        assert got["boleh_reset"]==(super_admin and canonical["asal"]=="data")
    native=await klien.get("/timbangan/pengaturan?bagian=operasional&mode=native")
    assert native.status_code==200
    assert all(p["nama"] in native.text for p in rows)
    assert ("Hanya Super Admin yang dapat mengubah bagian ini." in body["catatan"])==(who=="budi")

async def test_scope_and_url_rejected_before_read(klien,monkeypatch):
    await login(klien)
    async def forbidden(db):raise AssertionError("not called")
    monkeypatch.setattr(master,"_parameter_alat",forbidden)
    assert (await klien.get(API,headers={"X-TeraFlow-Scope":"other-company"})).status_code==409
    assert (await klien.get(API+"?perusahaan=other")).status_code==422

@pytest.mark.parametrize("failure",["database","definition"])
async def test_incomplete_read_never_exposes_partial_parameters(klien,monkeypatch,failure):
    await login(klien,"wahid")
    async def unavailable(db):
        if failure=="database":raise SQLAlchemyError("PRIVATE-SYNTHETIC")
        return []
    monkeypatch.setattr(master,"_parameter_alat",unavailable)
    r=await klien.get(API)
    assert r.status_code==503 and "parameter" not in r.json() and "PRIVATE-SYNTHETIC" not in r.text

@pytest.mark.parametrize("failure,status",[("expired",401),("denied",403),("scope",409)])
async def test_session_revalidated_after_read(klien,monkeypatch,failure,status):
    from app.timbangan.security import ButuhLogin,AksesDitolak
    await login(klien,"wahid")
    if failure=="scope":
        original=operasional.scope;calls=[]
        def changed(*args):
            calls.append(1);return original(*args) if len(calls)==1 else "scope-changed"
        monkeypatch.setattr(operasional,"scope",changed)
    else:
        async def expired(request):
            if failure=="expired":raise ButuhLogin()
            raise AksesDitolak("synthetic revoked")
        monkeypatch.setattr(operasional,"butuh_akun",expired)
    r=await klien.get(API,follow_redirects=False)
    assert r.status_code==status and "parameter" not in r.json()

async def test_shell_native_flag_and_post_feedback_fallback(klien,monkeypatch,tmp_path):
    await login(klien)
    (tmp_path/"index.html").write_text('<html><head><title>Partai kecil · TeraFlow</title></head><body><h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p><a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a></body></html>')
    monkeypatch.setattr(controllers,"DIST",tmp_path);monkeypatch.setenv("TERAFLOW_REACT_OPERASIONAL","1")
    r=await klien.get("/timbangan/pengaturan?bagian=operasional")
    assert r.headers["X-TeraFlow-Frontend"]=="react-pengaturan-v1" and "bagian=operasional&amp;mode=native" in r.text
    for extra in ("&mode=native","&ok=SINTETIS","&err=SINTETIS"):
        r=await klien.get("/timbangan/pengaturan?bagian=operasional"+extra)
        assert r.status_code==200 and "X-TeraFlow-Frontend" not in r.headers and "Kapasitas jembatan timbang" in r.text
    monkeypatch.setenv("TERAFLOW_REACT_OPERASIONAL","0")
    assert "X-TeraFlow-Frontend" not in (await klien.get("/timbangan/pengaturan?bagian=operasional")).headers

async def test_native_save_invalid_and_reset_keep_audit_and_read_contract(klien,app_uji):
    await _jadi_super(app_uji);await login(klien,"wahid")
    for value,expected in [("0",0),("12.000",1)]:
        r=await klien.post("/timbangan/pengaturan",data={"kunci":"kapasitas_jembatan_kg","nilai":value,"aksi":"simpan"})
        assert r.status_code==200
        async with database.SessionLocal() as db:
            assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=="UBAH_SETELAN"))==expected
    row=(await klien.get(API)).json()["parameter"][0]
    assert row["angka"]=="12000" and row["asal"]=="data" and row["boleh_reset"]
    await klien.post("/timbangan/pengaturan",data={"kunci":row["kunci"],"aksi":"bawaan"})
    row=(await klien.get(API)).json()["parameter"][0]
    assert row["asal"]=="environment" and not row["boleh_reset"]
    async with database.SessionLocal() as db:
        assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=="UBAH_SETELAN"))==2
        assert await db.scalar(select(func.count()).select_from(TimbanganConfig))==0

@pytest.mark.parametrize("who",["budi","wahid"])
async def test_read_only_roles_cannot_write_even_with_forged_form(klien,who):
    await login(klien,who)
    r=await klien.post("/timbangan/pengaturan",data={"kunci":"kapasitas_jembatan_kg","nilai":"12000","aksi":"simpan"},follow_redirects=False)
    assert r.status_code==403
    async with database.SessionLocal() as db:
        assert await db.scalar(select(func.count()).select_from(TimbanganConfig))==0

async def test_no_session_is_json_not_redirect(klien):
    r=await klien.get(API,follow_redirects=False)
    assert r.status_code==401 and r.json()["code"]=="SESSION_EXPIRED"
