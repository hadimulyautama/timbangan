"""Rincian tertaut dan retur: jawaban Rust harus sama dengan jawaban Python.

Dibandingkan lewat HTTP supaya uji ini tetap berlaku sesudah pintu depannya
ikut pindah ke Rust. Butuh `TERAFLOW_RUST_BIN` selain `UJI_PG_URL`.
"""
import json
import os
import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text

from app import config
from app.timbangan import klien_produksi, riwayat_rust, security, service
from app.timbangan.detail.persistence import linked_rust
from app.timbangan.models import (
    TimbanganAkun, TimbanganCetak, TimbanganKoreksiSiklus, TimbanganMuatan, TimbanganPemeriksaan,
    TimbanganSiklusPengiriman, TimbanganTransaksi,
)
from hmu_core import IntegrasiProdukPerusahaan, Pelanggan, Supplier
from hmu_identitas import peran as P
from hmu_identitas.model import Akun
from hmu_identitas.produk import INTEGRASI
from tests.pg.test_produk_terpisah import orang  # noqa: F401

pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(
    not Path(os.environ.get("TERAFLOW_RUST_BIN", "/tidak-ada")).is_file(), reason="TERAFLOW_RUST_BIN belum ada")]
ALAMAT = {"pk": "detail-transfer-pk", "kirim": "detail-pengiriman-siklus",
          "supplier": "detail-retur-supplier", "pelanggan": "detail-retur-pelanggan"}
WAKTU = datetime(2026, 12, 20, 1, 2, 3, 123456, tzinfo=timezone.utc)
LINTASAN = {"versi": 1, "asal": {"nama": "PK Luar"}, "tujuan": {"nama": "Gudang 2"}}


def _dasar(n, arah, jenis, **isi):
    return dict(kode=f"UJI-{n:03}", tanggal=date(2026, 12, 20), arah=arah, jenis_kode=jenis, cara_timbang="DUA_KALI",
                nomor_polisi="W 1234 AA", nama_sopir="Sopir “Uji”", timbang1_kg=Decimal("5000.005"), timbang1_waktu=WAKTU,
                timbang1_waktu_sistem=WAKTU, status_tiket="TERBUKA", perangkat_kode="P1", catatan="baris 1\nbaris 2") | isi


def _selesai(**isi):
    return dict(status_tiket="SELESAI", timbang2_kg=Decimal("13600.125"), timbang2_waktu=WAKTU + timedelta(hours=1),
                timbang2_waktu_sistem=WAKTU + timedelta(hours=1), berat_bermuatan_kg=Decimal("13600.125"),
                berat_kosong_kg=Decimal("5000.005"), netto_timbangan_kg=Decimal("8600.12"), jumlah_karung=172,
                tara_lain_kg=Decimal("1.5"), total_tara_kg=Decimal("22.14"), berat_barang_kg=Decimal("8577.98"),
                berat_acuan_kg=Decimal("8580"), selisih_kg=Decimal("-2.02"), selisih_persen=Decimal("-0.0235"),
                batas_bawah_kg=Decimal("8537.1"), batas_atas_kg=Decimal("8622.9"), status_kontrol="NORMAL") | isi


@pytest_asyncio.fixture
async def rust(mesin, orang, monkeypatch):  # noqa: F811
    diatur = replace(config.settings, database_url=os.environ["UJI_PG_URL"])
    for modul in (config, linked_rust):
        monkeypatch.setattr(modul, "settings", diatur)
    async with mesin() as db:
        ruang = json.dumps({"company_id": orang["cid"], "ruang_id": os.environ["HMU_RUANG_DATA"]})
        await db.execute(text("INSERT INTO setelan_pabrik VALUES ('ruang_data_perusahaan', :n)"), {"n": ruang})
        (await db.get(IntegrasiProdukPerusahaan, (orang["cid"], INTEGRASI))).aktif = True
        s, p = Supplier(nama_supplier="Pak Uji", status="aktif"), Pelanggan(nama_pelanggan="Toko Uji")
        kedua = TimbanganAkun(username="kedua", nama="Petugas kedua", role=P.ke_timbangan(P.OPERATOR), password_hash="x", perangkat_kode="P2")
        db.add_all([s, p, kedua])
        await db.commit()
        orang.update(sid=s.id, plid=p.id, kedua=kedua.id)
    await riwayat_rust.mulai()
    assert riwayat_rust._KEMAMPUAN.get("detail_tertaut_v1") is True
    yield orang
    await riwayat_rust.tutup()


async def _isi(mesin, o):
    """Semua keadaan yang boleh dibuka layar rincian, ditambah yang ditolaknya."""
    pk = lambda n, pid, status, **k: ("pk", _dasar(  # noqa: E731
        n, "TRANSFER", "TRANSFER", pengiriman_pk_id=pid, pengiriman_pk_status=status, lintasan_transfer=LINTASAN | {
            "_pengiriman_pk": {"id": pid, "total": "8580.50", "items": [{"lot": "LOT-1", "berat_kg": "8580.50"}]}}, **k))
    rs = lambda n, **k: ("supplier", _dasar(n, "RETUR_KELUAR", "RETUR_SUPPLIER", supplier_id=o["sid"], **k))  # noqa: E731
    rp = lambda n, **k: ("pelanggan", _dasar(n, "RETUR_MASUK", "RETUR_PELANGGAN", pelanggan_id=o["plid"], **k))  # noqa: E731
    batal = dict(status_transaksi="VOID", void_alasan="Salah tiket")
    paksa = dict(status_tiket="DITUTUP_PAKSA", tutup_paksa_alasan="Truk pulang")
    muat = {"muatan": [{"jenis_kode": "BERAS", "nama": "Beras", "jumlah_karung": 172, "berat_kg": "8580", "satuan": "karung",
                        "pelanggan_id": o["plid"], "pelanggan": "Toko Uji", "perintah_id": 4, "kode_perintah": "DO-4"}]}
    daftar = [pk(1, 41, "tertunda"), pk(2, 42, "selesai", **_selesai()), pk(3, 43, None, **_selesai(**batal)), pk(4, 44, "baru", **paksa),
              rs(5), rs(6, **_selesai(jumlah_revisi=2)), rs(7, **_selesai(**batal)), rs(8, **paksa),
              rp(9), rp(10, **_selesai()), rp(11, **_selesai(**batal)), rp(12, **paksa, pihak_nama="Nama ketikan"),
              ("kirim", _dasar(13, "KELUAR", "PENGIRIMAN", pelanggan_id=o["plid"], pengiriman_snapshot=muat, **_selesai())),
              rs(14, **_selesai())]
    ids = []
    async with mesin() as db:
        for jenis, nilai in daftar:
            t = TimbanganTransaksi(timbang1_petugas_id=o["pid"], timbang2_petugas_id=o["kedua"] if nilai.get("timbang2_kg") else None, **nilai)
            t.muatan = [TimbanganMuatan(urutan=i + 1, jenis_kode=nilai["jenis_kode"], jumlah_karung=86, tara_per_karung_kg=Decimal("0.12"),
                                        berat_acuan_kg=Decimal("4290"), nomor_acuan=f"DOK-{i}") for i in range(2)]
            db.add(t)
            await db.flush()
            for urutan, oleh in ((1, o["pid"]), (2, o["kedua"])):
                db.add(TimbanganCetak(transaksi_id=t.id, urutan=urutan, format="A5", ulang=urutan > 1, revisi=0,
                                      alasan="Kertas macet" if urutan > 1 else None, waktu=WAKTU, oleh_id=oleh))
            ids.append((jenis, t.id))
        siklus, tid = str(uuid.uuid4()), ids[12][1]
        db.add(TimbanganSiklusPengiriman(company_id=o["cid"], siklus_id=siklus, transaksi_id=tid, sidik_awal="a" * 64,
                                         identitas_sumber={}, akun_id=o["pid"]))
        await db.flush()
        t = await db.get(TimbanganTransaksi, tid)
        await db.refresh(t)
        db.add(TimbanganKoreksiSiklus(kunci=str(uuid.uuid4()), company_id=o["cid"], siklus_id=siklus, transaksi_id=tid, akun_id=o["pid"],
                                      sidik="b" * 64, status="confirmed", jawaban={},
                                      permintaan={"versi_tiket": service.versi_tiket(t), "versi_sumber": "0007"}))
        # Tiket yang sedang diperiksa tetap memakai halaman lengkap.
        db.add(TimbanganPemeriksaan(transaksi_id=ids[13][1]))
        await db.commit()
    return ids


async def _baca(klien, monkeypatch, jenis, tid, rust_aktif):
    monkeypatch.setenv("TERAFLOW_RUST_LINKED_DETAIL", "1" if rust_aktif else "0")
    r = await klien.get(f"/timbangan/api/v1/{ALAMAT[jenis]}", params={"id": tid})
    return r.status_code, r.headers.get("x-teraflow-detail-reader"), r.json()


async def test_jawaban_rust_sama_dengan_python(mesin, klien, rust, monkeypatch):
    ids = await _isi(mesin, rust)
    klien.cookies.set(security.NAMA_COOKIE, security.buat_token(rust["pid"]))
    keadaan = []
    for jenis, tid in ids:
        python = await _baca(klien, monkeypatch, jenis, tid, False)
        dari_rust = await _baca(klien, monkeypatch, jenis, tid, True)
        assert dari_rust[0] == python[0] == 200 and dari_rust[2] == python[2], (jenis, tid)
        # Inilah yang hilang diam-diam sebelumnya: datanya benar, tetapi dari Python.
        assert (python[1], dari_rust[1]) == ("native-readonly", "laravel-rust"), (jenis, tid)
        keadaan.append(dari_rust[2]["state"])
    assert keadaan == ["detail"] * 13 + ["native"]
    for jenis in ALAMAT:
        assert (await _baca(klien, monkeypatch, jenis, 999999, True))[::2] == (await _baca(klien, monkeypatch, jenis, 999999, False))[::2]


async def test_rust_menolak_akun_berubah_dan_padam_kembali_ke_python(mesin, klien, rust, monkeypatch):
    ids = await _isi(mesin, rust)
    async with mesin() as db:
        akun = await db.get(TimbanganAkun, rust["pid"])
    akun.role = P.ke_timbangan(P.ADMIN)
    assert await linked_rust.read("pk", ids[0][1], akun) is None  # peran di sesi berbeda dari haknya
    klien.cookies.set(security.NAMA_COOKIE, security.buat_token(rust["pid"]))
    await riwayat_rust.tutup()
    status, pembaca, isi = await _baca(klien, monkeypatch, "supplier", ids[5][1], True)
    assert (status, pembaca, isi["state"]) == (200, "native-readonly", "detail")


async def test_asal_retur_tanpa_tiket_sampai_ke_layar(mesin, klien, rust, monkeypatch):
    ids = await _isi(mesin, rust)
    jenis, tid = ids[5]
    async with mesin() as db:
        bersama = Akun(username="uji", status="aktif", password_hash="x", token_version=1, user_id=rust["uid"])
        db.add(bersama)
        await db.flush()
        (await db.get(TimbanganAkun, rust["pid"])).akun_id = bersama.id
        await db.commit()
        kode = (await db.get(TimbanganTransaksi, tid)).kode

    async def jawab(tiket_id, akun_id, *, lihat=None):
        return dict(tiket_id=tid, kode_tiket=kode, arah="RETUR_KELUAR", supplier_id=rust["sid"], status="diajukan", pengajuan=dict(
            id=7, kode="RS-7", supplier="Pak Uji", supplier_id=rust["sid"], penerimaan="MASUK-1", penerimaan_tiket_id=None, alasan="Basah",
            total_kg="50", items=[dict(kunci_sumber="bp:9", kode="GB", nama="Gabah", satuan="kg", jumlah="50", bobot_kg="50")]))

    monkeypatch.setattr(klien_produksi, "detail_retur_supplier", jawab)
    klien.cookies.set(security.NAMA_COOKIE, security.buat_token_bersama(bersama.id, versi=1))
    status, pembaca, isi = await _baca(klien, monkeypatch, jenis, tid, True)
    assert (status, pembaca) == (200, "laravel-rust")
    assert isi["ticket"]["supplier_return"]["source"]["pengajuan"]["penerimaan_tiket_id"] is None
