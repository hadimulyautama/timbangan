"""Versi, catatan perubahan, dan klaim tiket: pengganti kunci lintas aplikasi."""
import asyncio
import importlib.util
import uuid
from dataclasses import replace
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import select, text

from app.timbangan import service
from app.timbangan.klaim.business import services as klaim
from app.timbangan.klaim.persistence import dao
from app.timbangan.klaim.persistence.models import KlaimTiket
from app.timbangan.klaim.presentation import endpoints
from app.timbangan.models import TimbanganAkun, TimbanganTransaksi
from hmu_core import AksesProdukAnggota, IntegrasiProdukPerusahaan, Supplier
from hmu_identitas import peran as P
from hmu_identitas.produk import INTEGRASI, TERAFLOW
from tests.pg.test_produk_terpisah import orang  # noqa: F401

pytestmark = pytest.mark.asyncio
AKAR = Path(__file__).resolve().parents[2]


@pytest_asyncio.fixture
async def pos(mesin, orang):  # noqa: F811
    """Skema `create_all` tak membawa pemicu; pasang dari migrasinya sendiri."""
    async with mesin.kw["bind"].begin() as c:
        if not await c.scalar(text("SELECT 1 FROM pg_trigger WHERE tgname='trg_timbangan_transaksi_versi'")):
            spec = importlib.util.spec_from_file_location("m0053", AKAR / "migrations/versions/0053_versi_klaim_tiket.py")
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            skema = await c.scalar(text("SELECT current_schema()"))
            perintah = []
            m.pasang_pemicu(perintah.append, skema)
            for sql in perintah:
                await c.exec_driver_sql(sql)
    async with mesin() as db:
        (await db.get(AksesProdukAnggota, (orang["cid"], orang["uid"], TERAFLOW))).peran = P.ADMIN
        (await db.get(IntegrasiProdukPerusahaan, (orang["cid"], INTEGRASI))).aktif = True
        s = Supplier(nama_supplier="Pak Uji", status="aktif", kledo_contact_id=11)
        db.add(s)
        await db.commit()
        orang["sid"] = s.id
    return orang


async def _tiket(mesin, pos, plat="W 1 AA") -> int:
    async with mesin() as db:
        t = await service.simpan_timbang_pertama(db, akun=await db.get(TimbanganAkun, pos["pid"]),
            data=service.InputTimbang(kunci=str(uuid.uuid4()), arah="MASUK", jenis_kode="GABAH_BASAH", berat_kg=13600,
                                      supplier_id=pos["sid"], nomor_polisi=plat, nama_sopir="A"))
        return t.id


async def _versi(mesin, tid) -> int:
    async with mesin() as db:
        return (await dao.baca_tiket(db, tid))["versi"]


async def _ajukan(mesin, tid, versi, kunci=None, pemakai="penerimaan"):
    async with mesin() as db:
        return await klaim.ajukan(db, tid=tid, kunci=kunci or str(uuid.uuid4()), pemakai=pemakai, versi=versi)


async def _semua(mesin, sesudah="", batas=100):
    async with mesin() as db:
        return await klaim.perubahan(db, sesudah=sesudah, batas=batas)


async def test_versi_naik_di_setiap_perubahan_dan_hapus_tetap_berjejak(mesin, pos):
    tid = await _tiket(mesin, pos)
    awal = await _versi(mesin, tid)
    async with mesin() as db:
        akun = await db.get(TimbanganAkun, pos["pid"])
        kode = (await db.get(TimbanganTransaksi, tid)).kode
        await service.simpan_timbang_kedua(db, akun=akun, kode=kode, berat_kg=3600, muatan=[
            service.InputMuatan(jenis_kode="GABAH_BASAH", jumlah_karung=200, tara_per_karung_kg=.12)])
    kedua = await _versi(mesin, tid)
    assert kedua > awal
    # Penulis SQL langsung (Rust, PadiFlow) ikut terhitung; sentuhan tanpa isi tidak.
    async with mesin() as db:
        await db.execute(text("UPDATE timbangan_transaksi SET updated_at=now() WHERE id=:i"), {"i": tid})
        await db.commit()
    assert await _versi(mesin, tid) == kedua
    async with mesin() as db:
        await db.execute(text("UPDATE timbangan_muatan SET jumlah_karung=201 WHERE transaksi_id=:i"), {"i": tid})
        await db.commit()
    ketiga = await _versi(mesin, tid)
    assert ketiga > kedua
    async with mesin() as db:
        isi = await dao.baca_tiket(db, tid)
        assert isi["tiket"]["timbang1_kg"] == "13600.000" and isi["muatan"][0]["jumlah_karung"] == 201
        akun = await db.get(TimbanganAkun, pos["pid"])
        await service.void_transaksi(db, akun=akun, trx=await db.get(TimbanganTransaksi, tid), alasan="uji")
    assert await _versi(mesin, tid) > ketiga
    async with mesin() as db:
        akun = await db.get(TimbanganAkun, pos["pid"])
        akun.role = P.ke_timbangan(P.SUPERADMIN)
        await service.hapus_transaksi(db, akun=akun, trx=await db.get(TimbanganTransaksi, tid), alasan="uji")
    terakhir = (await _semua(mesin))["perubahan"][-1]
    assert (terakhir["tiket_id"], terakhir["dihapus"], terakhir["tiket"]) == (tid, True, None)


async def test_perubahan_yang_terlambat_commit_tidak_terlewat(mesin, pos):
    a, b, c = [await _tiket(mesin, pos, f"W {i} AA") for i in range(1, 4)]
    hal1 = await _semua(mesin, batas=2)
    assert [x["tiket_id"] for x in hal1["perubahan"]] == [a, b] and hal1["lanjut"]
    hal2 = await _semua(mesin, hal1["penanda"])
    assert [x["tiket_id"] for x in hal2["perubahan"]] == [c] and not hal2["lanjut"]
    ubah = text("UPDATE timbangan_transaksi SET catatan=:k WHERE id=:i")
    async with mesin() as lambat, mesin() as cepat:
        await lambat.execute(ubah, {"k": "lambat", "i": a})
        await cepat.execute(ubah, {"k": "cepat", "i": b})
        await cepat.commit()
        # `b` sudah commit, tetapi ditahan: melewatkannya sekarang aman,
        # memajukan penanda melewati `a` tidak.
        tahan = await _semua(mesin, hal2["penanda"])
        assert tahan["perubahan"] == [] and tahan["penanda"] == hal2["penanda"]
        await lambat.commit()
    akhir = await _semua(mesin, tahan["penanda"])
    assert [x["tiket_id"] for x in akhir["perubahan"]] == [a, b]
    with pytest.raises(klaim.Tolak) as e:
        await _semua(mesin, "999999999999.1")
    assert e.value.kode == "PENANDA_ASING"


async def test_dua_petugas_bersamaan_hanya_satu_yang_memegang(mesin, pos):
    tid = await _tiket(mesin, pos)
    v = await _versi(mesin, tid)
    hasil = await asyncio.gather(*(_ajukan(mesin, tid, v) for _ in range(6)), return_exceptions=True)
    menang = [h for h in hasil if isinstance(h, dict)]
    assert len(menang) == 1 and {h.kode for h in hasil if not isinstance(h, dict)} == {"SUDAH_DIPAKAI"}
    # Jawaban yang hilang di jalan: kunci yang sama mendapat klaim yang sama.
    kunci = menang[0]["klaim"]["kunci"]
    ulang = await _ajukan(mesin, tid, v, kunci)
    assert ulang["ulangan"] and ulang["klaim"] == menang[0]["klaim"]
    lain = await _tiket(mesin, pos, "W 2 AA")
    with pytest.raises(klaim.Tolak) as e:
        await _ajukan(mesin, lain, await _versi(mesin, lain), kunci)
    assert e.value.kode == "KUNCI_DIPAKAI"


async def test_satu_kunci_untuk_dua_tiket_bersamaan(mesin, pos):
    a, b = await _tiket(mesin, pos), await _tiket(mesin, pos, "W 2 AA")
    va, vb, kunci = await _versi(mesin, a), await _versi(mesin, b), str(uuid.uuid4())
    hasil = await asyncio.gather(_ajukan(mesin, a, va, kunci), _ajukan(mesin, b, vb, kunci), return_exceptions=True)
    assert sum(isinstance(h, dict) for h in hasil) == 1
    assert [h.kode for h in hasil if not isinstance(h, dict)] == ["KUNCI_DIPAKAI"]


async def test_tiket_berubah_batal_atau_sedang_dikunci_tidak_bisa_diklaim(mesin, pos):
    tid = await _tiket(mesin, pos)
    v = await _versi(mesin, tid)
    async with mesin() as lain:
        await lain.execute(text("SELECT 1 FROM timbangan_transaksi WHERE id=:i FOR UPDATE"), {"i": tid})
        with pytest.raises(klaim.Tolak) as e:
            await _ajukan(mesin, tid, v)
        assert e.value.kode == "TIKET_SIBUK"
        await lain.execute(text("UPDATE timbangan_transaksi SET timbang1_kg=13000 WHERE id=:i"), {"i": tid})
        await lain.commit()
    with pytest.raises(klaim.Tolak) as e:
        await _ajukan(mesin, tid, v)
    assert e.value.kode == "VERSI_BERUBAH" and e.value.rincian["versi"] > v
    async with mesin() as db:
        await service.void_transaksi(db, akun=await db.get(TimbanganAkun, pos["pid"]),
                                     trx=await db.get(TimbanganTransaksi, tid), alasan="uji")
    with pytest.raises(klaim.Tolak) as e:
        await _ajukan(mesin, tid, await _versi(mesin, tid))
    assert e.value.kode == "TIKET_BATAL"
    async with mesin() as db:
        assert (await db.scalars(select(KlaimTiket))).all() == []


@pytest_asyncio.fixture
async def http(mesin, pos, monkeypatch):
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    import os
    app = FastAPI()
    app.include_router(endpoints.router)
    monkeypatch.setattr(endpoints, "settings", replace(endpoints.settings, internal_api_token="rahasia-uji"))
    kepala = {"X-Internal-Token": "rahasia-uji", "X-HMU-Company": str(pos["cid"]),
              "X-HMU-Ruang": os.environ["HMU_RUANG_DATA"]}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://uji", headers=kepala) as c:
        yield c


async def test_pintu_tertutup_tanpa_token_perusahaan_atau_integrasi(mesin, pos, http, monkeypatch):
    tid = await _tiket(mesin, pos)
    alamat = f"/internal/v1/tiket/{tid}"
    assert (await http.get(alamat)).status_code == 200
    assert (await http.get(alamat, headers={"X-Internal-Token": "salah"})).status_code == 403
    assert (await http.get(alamat, headers={"X-HMU-Company": "999"})).status_code == 403
    assert (await http.get(alamat, headers={"X-HMU-Ruang": str(uuid.uuid4())})).status_code == 403
    v, kunci = (await http.get(alamat)).json()["versi"], str(uuid.uuid4())
    isian = {"kunci": kunci, "pemakai": "penerimaan", "versi": v}
    assert (await http.post(alamat + "/klaim", json={**isian, "harga": 1})).status_code == 422
    assert (await http.post(alamat + "/klaim", json=isian)).status_code == 200
    async with mesin() as db:
        (await db.get(IntegrasiProdukPerusahaan, (pos["cid"], INTEGRASI))).aktif = False
        await db.commit()
    assert (await http.get("/internal/v1/tiket/perubahan")).status_code == 403
    assert (await http.post(alamat + "/klaim", json=isian)).status_code == 403
    # Yang terlanjur dipegang tetap bisa diselesaikan sesudah sakelar mati.
    assert (await http.post(f"/internal/v1/klaim/{kunci}/lepas", json={"alasan": "tidak jadi"})).status_code == 200
    monkeypatch.setattr(endpoints, "settings", replace(endpoints.settings, internal_api_token=""))
    assert (await http.get(alamat)).status_code == 404


async def test_daur_klaim_lewat_http(mesin, pos, http):
    tid = await _tiket(mesin, pos)
    r = await http.get(f"/internal/v1/tiket/{tid}")
    assert r.json()["klaim"] is None and r.headers["cache-control"] == "private, no-store"
    kunci, v = str(uuid.uuid4()), r.json()["versi"]
    isian = {"kunci": kunci, "pemakai": "penerimaan", "versi": v}
    r = await http.post(f"/internal/v1/tiket/{tid}/klaim", json=isian)
    assert r.json()["klaim"]["status"] == "dipegang" and r.json()["tiket"]["timbang1_kg"] == "13600.000"
    alamat = f"/internal/v1/klaim/{kunci}"
    for _ in range(2):
        r = await http.post(alamat + "/tercatat", json={"acuan": "GB-1"})
        assert r.status_code == 200 and r.json()["klaim"]["acuan"] == "GB-1"
    assert (await http.post(alamat + "/tercatat", json={"acuan": "GB-2"})).json()["kode"] == "ACUAN_BERBEDA"
    r = await http.post(f"/internal/v1/tiket/{tid}/klaim", json={**isian, "kunci": str(uuid.uuid4())})
    assert r.status_code == 409 and "GB-1" in r.json()["pesan"]
    for _ in range(2):
        assert (await http.post(alamat + "/lepas", json={"alasan": "Penerimaan dibatalkan"})).status_code == 200
    assert (await http.post(alamat + "/tercatat", json={"acuan": "GB-1"})).json()["kode"] == "KLAIM_DILEPAS"
    assert (await http.post(f"/internal/v1/tiket/{tid}/klaim", json=isian)).json()["kode"] == "KLAIM_DILEPAS"
    r = await http.post(f"/internal/v1/tiket/{tid}/klaim", json={**isian, "kunci": str(uuid.uuid4())})
    assert r.status_code == 200
    assert (await http.post(f"/internal/v1/klaim/{uuid.uuid4()}/lepas", json={"alasan": "tidak ada"})).status_code == 404
