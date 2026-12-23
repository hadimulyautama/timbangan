"""Delta HTTP audit asli dengan fixture SQLite in-memory existing, tanpa peer."""
import json
from urllib.parse import parse_qs,urlsplit
import pytest
from bs4 import BeautifulSoup
from sqlalchemy import select,func
from sqlalchemy.exc import SQLAlchemyError
from test_web import app_uji,klien,login,_jadi_super
from app import database
from app.timbangan import service
from app.timbangan.db import sekarang,hari_ini
from app.timbangan.models import TimbanganAudit,TimbanganAkun
from app.timbangan.audit_ui import presentation

async def super_login(client,app):
    await _jadi_super(app,"miftah");await login(client,"miftah")

async def seed():
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=="miftah"))
        events=[dict(akun_id=actor.id,akun_nama=actor.nama,aksi="KOREKSI",entitas="transaksi",entitas_id="SINTETIS-1",ringkasan="SINTETIS angka dipertahankan",nilai_sebelum=json.dumps({"timbang1_kg":"13990.5","tara_per_karung_kg":"0.0858","catatan":None}),nilai_sesudah=json.dumps({"timbang1_kg":"13990.5","catatan":"<img src=x onerror=alert(1)>"})),dict(akun_id=None,akun_nama="Nama historis",aksi="HAPUS",entitas="transaksi",entitas_id="SINTETIS-2",ringkasan="SINTETIS akun dihapus",nilai_sebelum="format lama <b>tetap teks</b>"),dict(akun_id=None,akun_nama="perbaikan sistem",aksi="PERBAIKAN",entitas="transaksi",entitas_id="SINTETIS-3",ringkasan="SINTETIS perbaikan")]
        for event in events:db.add(TimbanganAudit(waktu=sekarang(),perangkat_kode="SYNTH",ip="192.0.2.1",**event))
        await db.commit()

async def count():
    async with database.SessionLocal() as db:return await db.scalar(select(func.count()).select_from(TimbanganAudit))

async def test_audit_projection_matches_native_and_never_calls_peer(klien,app_uji,monkeypatch):
    await super_login(klien,app_uji);await seed()
    from app.timbangan import klien_produksi
    async def forbidden(*a,**k):raise AssertionError("audit must not call peer")
    monkeypatch.setattr(klien_produksi,"_minta",forbidden)
    before=await count()
    response=await klien.get("/timbangan/api/v1/audit?cari=SINTETIS")
    assert response.status_code==200 and response.headers["cache-control"]=="no-store"
    body=response.json();native=await klien.get("/timbangan/audit?cari=SINTETIS&mode=native")
    dom=BeautifulSoup(native.text,"html.parser")
    assert len(body["baris"])==3 and body["per_halaman"]==20
    native_rows=dom.select("table tbody tr")
    assert [[x.get_text(" ",strip=True) for x in row.select("td")[:4]] for row in native_rows]==[[row["waktu"],row["oleh"]+(" "+row["penanda"] if row["penanda"] else ""),row["aksi"],row["objek"]] for row in body["baris"]]
    correction=next(row for row in body["baris"] if row["aksi"]=="KOREKSI")
    assert {p["label"]:p["nilai"] for p in correction["sebelum"]}=={"timbang1 kg":"13990.5","tara per karung kg":"0.0858","catatan":"—"}
    assert "nilai_sebelum" not in response.text and "password_hash" not in response.text
    assert await count()==before

@pytest.mark.parametrize("who",["budi","wahid"])
async def test_audit_super_admin_gate_is_unchanged(klien,who):
    await login(klien,who)
    assert (await klien.get("/timbangan/audit")).status_code==403
    r=await klien.get("/timbangan/api/v1/audit")
    assert r.status_code==403 and r.json()["code"]=="ACCESS_DENIED" and "baris" not in r.text

async def test_audit_no_session_is_existing_json_error(klien):
    r=await klien.get("/timbangan/api/v1/audit",follow_redirects=False)
    assert r.status_code==401 and r.json()["code"]=="SESSION_EXPIRED"

async def test_audit_scope_and_query_reject_before_read(klien,app_uji,monkeypatch):
    await super_login(klien,app_uji)
    async def forbidden(*a,**k):raise AssertionError("reject before audit read")
    monkeypatch.setattr(presentation,"bahan",forbidden)
    assert (await klien.get("/timbangan/api/v1/audit",headers={"X-TeraFlow-Scope":"different-room"})).status_code==409
    assert (await klien.get("/timbangan/api/v1/audit?company_id=other")).status_code==422

@pytest.mark.parametrize("role",["ADMIN","nonaktif"])
async def test_audit_revocation_during_read_never_returns_rows(klien,app_uji,monkeypatch,role):
    await super_login(klien,app_uji);await seed();original=presentation.bahan
    async def changed(db,q):
        data=await original(db,q)
        async with database.SessionLocal() as other:
            a=await other.scalar(select(TimbanganAkun).where(TimbanganAkun.username=="miftah"))
            if role=="nonaktif":a.status=role
            else:a.role=role
            a.token_version+=1;await other.commit()
        return data
    monkeypatch.setattr(presentation,"bahan",changed)
    r=await klien.get("/timbangan/api/v1/audit",follow_redirects=False)
    assert r.status_code in (401,403,409) and "baris" not in r.text and "SINTETIS" not in r.text

async def test_audit_database_error_has_no_partial_projection(klien,app_uji,monkeypatch):
    await super_login(klien,app_uji)
    async def failed(*a):raise SQLAlchemyError("private-synthetic-driver-detail")
    monkeypatch.setattr(presentation,"bahan",failed)
    r=await klien.get("/timbangan/api/v1/audit")
    assert r.status_code==503 and r.json()["code"]=="READ_UNAVAILABLE" and "private-synthetic" not in r.text

async def test_audit_pagination_preserves_filters_without_writes(klien,app_uji):
    await super_login(klien,app_uji)
    async with database.SessionLocal() as db:
        for n in range(51):db.add(TimbanganAudit(waktu=sekarang(),aksi="KOREKSI",entitas="transaksi",entitas_id=str(n),ringkasan="FILTER A & B"))
        await db.commit()
    before=await count();url="/timbangan/api/v1/audit?per_halaman=50&aksi=KOREKSI&cari=FILTER%20A%20%26%20B"
    first=(await klien.get(url)).json();assert first["total"]==51 and len(first["baris"])==50
    query=parse_qs(urlsplit(first["berikutnya"]).query);assert query["hal"]==["2"] and query["cari"]==["FILTER A & B"]
    second=(await klien.get("/timbangan/api/v1/audit?"+urlsplit(first["berikutnya"]).query)).json()
    assert len(second["baris"])==1 and second["berikutnya"] is None and second["sebelumnya"]
    assert not ({r["id"] for r in first["baris"]}&{r["id"] for r in second["baris"]})
    assert (await klien.post("/timbangan/api/v1/audit",json={})).status_code==405
    assert await count()==before

async def test_audit_shell_legacy_flags_and_noscript_fallback(klien,app_uji,monkeypatch,tmp_path):
    await super_login(klien,app_uji)
    (tmp_path/"index.html").write_text('<html><head><title>Partai kecil · TeraFlow</title></head><body><h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p><noscript><a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a></noscript></body></html>')
    monkeypatch.setattr(presentation,"DIST",tmp_path);monkeypatch.setenv("TERAFLOW_REACT_AUDIT","1")
    r=await klien.get("/timbangan/audit?cari=A%26B")
    assert r.headers["X-TeraFlow-Frontend"]=="react-audit-v1" and "cari=A%26B&amp;mode=native" in r.text
    for suffix in ("?mode=native","?ok=synthetic","?err=synthetic"):
        r=await klien.get("/timbangan/audit"+suffix);assert "X-TeraFlow-Frontend" not in r.headers and 'name="dari"' in r.text
    monkeypatch.setenv("TERAFLOW_REACT_AUDIT","0")
    assert "X-TeraFlow-Frontend" not in (await klien.get("/timbangan/audit")).headers
    monkeypatch.setenv("TERAFLOW_REACT_AUDIT","1");(tmp_path/"index.html").unlink()
    assert "X-TeraFlow-Frontend" not in (await klien.get("/timbangan/audit")).headers
