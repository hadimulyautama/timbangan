"""Uji skema modul Timbangan.

Dua hal dijaga di sini:

  1. Migrasi 0022 dan model SQLAlchemy tetap sepadan — kolom demi kolom.
     Tanpa uji ini, menambah kolom di model tanpa menambahnya di migrasi baru
     ketahuan saat deploy ke Railway.
  2. Tidak ada kolom harga atau nilai uang di tabel `timbangan_*`. Aturan
     "operator pos timbang tidak boleh tahu harga" ditegakkan oleh ketiadaan
     kolom; uji ini yang menahannya agar tidak diam-diam ditambahkan kembali.
"""
from __future__ import annotations

import importlib.util
import pathlib
from unittest.mock import patch

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

import app.models  # noqa: F401  (daftarkan suppliers)
from app.database import Base
from app.timbangan import models as M  # noqa: F401
from app.timbangan.klaim.persistence import models as MK  # noqa: F401

AKAR = pathlib.Path(__file__).resolve().parents[2]
MIGRASI = (
    AKAR / "migrations" / "versions" / "0022_timbangan.py",
    AKAR / "migrations" / "versions" / "0023_timbangan_config.py",
    AKAR / "migrations" / "versions" / "0024_timbangan_aturan_cetak.py",
    AKAR / "migrations" / "versions" / "0025_timbangan_cetak_format.py",
    AKAR / "migrations" / "versions" / "0027_pelanggan_transaksi.py",
    AKAR / "migrations" / "versions" / "0028_timbangan_partai.py",
    # 0029 hanya melebarkan kolom `arah`, jadi tak mengubah daftar kolom —
    # ia sengaja tak ada di sini.
    AKAR / "migrations" / "versions" / "0030_timbangan_nomor_atomik.py",
    AKAR / "migrations" / "versions" / "0032_partai_kunci_baris.py",
    AKAR / "migrations" / "versions" / "0033_cetak_revisi.py",
    AKAR / "migrations" / "versions" / "0034_sesi_versi.py",
    AKAR / "migrations" / "versions" / "0035_indeks_tiket.py",
    AKAR / "migrations" / "versions" / "0036_indeks_duplikat.py",
    AKAR / "migrations" / "versions" / "0037_identitas_bersama.py",
    AKAR / "migrations" / "versions" / "0039_jasa_masuk.py",
    AKAR / "migrations" / "versions" / "0041_tanda_jasa.py",
    AKAR / "migrations" / "versions" / "0042_muatan_produk_bersama.py",
    AKAR / "migrations" / "versions" / "0044_kiriman_luring.py",
    AKAR / "migrations" / "versions" / "0045_sopir_unik.py",
    AKAR / "migrations" / "versions" / "0046_sopir_alias.py",
    AKAR / "migrations" / "versions" / "0047_pengiriman_snapshot.py",
    AKAR / "migrations" / "versions" / "0048_lintasan_transfer.py",
    AKAR / "migrations" / "versions" / "0049_pekerjaan_cetak.py",
    AKAR / "migrations" / "versions" / "0051_pengiriman_pk.py",
    AKAR / "migrations" / "versions" / "0052_siklus_pengiriman.py",
    AKAR / "migrations" / "versions" / "0053_versi_klaim_tiket.py",
    AKAR / "migrations" / "versions" / "0054_pantau_klaim.py",
    AKAR / "migrations" / "versions" / "0055_pemakaian_padiflow.py",
    AKAR / "migrations" / "versions" / "0056_salinan.py",
    AKAR / "migrations" / "versions" / "0057_penulis_audit.py",
)

# Daftar di atas DITULIS TANGAN, dan karena itu ia basi tiap kali ada migrasi
# baru yang menambah kolom. Penjaga di bawah menyebutkannya lebih dulu, supaya
# yang gagal berbunyi "migrasi 0031 belum didaftarkan" alih-alih "KeyError:
# 'timbangan_anu'" — kegagalan yang terbacanya seperti model rusak.
#: Migrasi yang TIDAK mengubah daftar kolom, jadi tak perlu ikut diterapkan
#: di sini. Disebut satu per satu berikut alasannya — bukan dilewati diam-diam,
#: karena "tidak mengubah kolom" adalah klaim yang bisa keliru.
TANPA_KOLOM_BARU = {
    "0029_timbangan_retur.py": "hanya melebarkan String(10) → String(16)",
    "0031_semai_penghitung_nomor.py": "hanya mengisi data, tak menambah kolom",
    "0038_kunci_baris_64.py": "hanya melebarkan String(36) → String(64) (R-T-01)",
    "0040_jasa_tiga_komoditas.py": "hanya mengisi data (membuka boleh_jasa)",
    "0043_jasa_beras_masuk.py": "hanya mengisi data (membuka boleh_jasa Beras masuk)",
    "0050_indeks_urut_aktif.py": "hanya menambah indeks urutan, tanpa kolom baru",
}
# Migrasi 0042 menambah kolom serta FK ke master milik aplikasi lain. Uji ini
# membangun skema SQLite sementara untuk mencocokkan kolom; FK lintas aplikasi
# sudah diuji di PostgreSQL dan tidak dapat ditambahkan lewat ALTER SQLite.


def _migrasi_belum_terdaftar() -> list[str]:
    """Migrasi rantai ini yang belum disebut di MIGRASI maupun TANPA_KOLOM_BARU.

    ⚠ POLANYA DULU `00*_timbangan*.py`, DAN JARINGNYA BOLONG. Hanya migrasi
    paling awal yang dinamai begitu; sejak 0032 namanya menyebut perkaranya
    (`0032_partai_kunci_baris`, `0033_cetak_revisi`, `0038_kunci_baris_64`, …),
    jadi TUJUH migrasi lolos dari penjaga ini — termasuk `0039_jasa_masuk`,
    yang memang menambah kolom dan karena itu wajib ikut diterapkan di sini.

    Yang menutupinya: migrasi 0032–0038 kebetulan sudah terdaftar tangan, jadi
    uji perbandingan kolomnya tetap benar dan tak ada yang pernah gagal. Penjaga
    yang diam bukan penjaga yang bekerja — ia hanya belum diuji.

    Seluruh `00*.py` di folder ini milik rantai modul ini (rantai penggilingan
    ada di repo sebelah), jadi polanya memang boleh seluas itu. Batas `> "0028"`
    tetap: 0022–0028 adalah pondasi yang sudah disebut satu per satu di atas.
    """
    ada = {p.name for p in MIGRASI} | set(TANPA_KOLOM_BARU)
    semua = sorted(
        p.name for p in (AKAR / "migrations" / "versions").glob("00*.py")
    )
    return [n for n in semua if n not in ada and n > "0028"]

# Kata yang tidak boleh muncul sebagai nama kolom di modul ini.
KATA_UANG = (
    "harga", "price", "rupiah", "nilai_rp", "biaya", "total_bayar",
    "potongan", "refaksi", "amount", "tarif",
)


def tabel_model() -> list[str]:
    return sorted(t for t in Base.metadata.tables if t.startswith("timbangan_"))


@pytest.fixture(scope="module")
def kolom_migrasi() -> dict[str, set[str]]:
    """Jalankan seluruh migrasi modul di SQLite sementara, di atas induk tiruan."""
    modul = []
    for berkas in MIGRASI:
        spec = importlib.util.spec_from_file_location(berkas.stem, berkas)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        modul.append(m)

    mesin = sa.create_engine("sqlite://")
    with mesin.begin() as conn:
        for induk in ("users", "suppliers", "purchase_batches", "pk_purchase_batches",
                      "produksi_akun"):
            conn.exec_driver_sql(f"CREATE TABLE {induk} (id INTEGER PRIMARY KEY)")

        with Operations.context(MigrationContext.configure(conn)):
            for m in modul:
                if m.__name__ == "0042_muatan_produk_bersama":
                    with patch.object(m.op, "create_foreign_key", return_value=None):
                        m.upgrade()
                else:
                    m.upgrade()

        pemeriksa = sa.inspect(conn)
        return {
            nama: {k["name"] for k in pemeriksa.get_columns(nama)}
            for nama in pemeriksa.get_table_names()
            if nama.startswith("timbangan_")
        }


def test_migrasi_membuat_semua_tabel_model(kolom_migrasi):
    belum = _migrasi_belum_terdaftar()
    assert not belum, (
        f"migrasi belum didaftarkan di MIGRASI: {', '.join(belum)} — "
        "tambahkan, kalau tidak uji ini menjaga skema yang sudah usang")
    assert sorted(kolom_migrasi) == tabel_model()
    # Pekerjaan cetak terikat konteks menambah satu tabel pada 0049.
    # Versi dan klaim tiket menambah dua tabel pada 0053.
    # Catatan selisih penjaga menambah satu tabel pada 0054.
    assert len(kolom_migrasi) == 28


@pytest.mark.parametrize("nama", tabel_model())
def test_kolom_migrasi_sama_dengan_model(nama, kolom_migrasi):
    assert kolom_migrasi[nama] == set(Base.metadata.tables[nama].columns.keys())


@pytest.mark.parametrize("nama", tabel_model())
def test_tidak_ada_kolom_uang(nama):
    """Kerahasiaan harga diwujudkan lewat rancangan, bukan penyembunyian."""
    melanggar = [
        kolom for kolom in Base.metadata.tables[nama].columns.keys()
        if any(kata in kolom.lower() for kata in KATA_UANG)
    ]
    assert not melanggar, f"{nama} memuat kolom bernuansa uang: {melanggar}"


def test_transaksi_menyimpan_kedua_petugas():
    """Timbang pertama & kedua bisa dilakukan orang berbeda — keduanya tercatat."""
    kolom = Base.metadata.tables["timbangan_transaksi"].columns.keys()
    assert "timbang1_petugas_id" in kolom
    assert "timbang2_petugas_id" in kolom
    assert "timbang1_waktu" in kolom and "timbang1_waktu_sistem" in kolom
    assert "timbang2_waktu" in kolom and "timbang2_waktu_sistem" in kolom


def test_jembatan_integrasi_disiapkan_kosong():
    kolom = Base.metadata.tables["timbangan_transaksi"].columns
    assert kolom["purchase_batch_id"].nullable
    assert kolom["pk_purchase_batch_id"].nullable


def test_migrasi_revisi_aturan_benar_benar_mengubah_baris(kolom_migrasi):
    """Penyemaian tidak pernah menimpa, jadi revisi aturan HARUS lewat migrasi.

    Tanpa uji ini, mengubah `logic.py` saja akan terasa berhasil di laptop
    (tabel masih kosong, jadi disemai dari kode) tetapi diam-diam tidak
    berpengaruh di produksi yang barisnya sudah ada.
    """
    import importlib.util

    berkas = AKAR / "migrations" / "versions" / "0024_timbangan_aturan_cetak.py"
    spec = importlib.util.spec_from_file_location(berkas.stem, berkas)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)

    mesin = sa.create_engine("sqlite://")
    with mesin.begin() as conn:
        conn.exec_driver_sql(
            "create table timbangan_jenis "
            "(kode text, arah text, rahasia boolean, cetak_bukti boolean)"
        )
        # Keadaan SEBELUM revisi, seperti yang tersemai di produksi.
        conn.exec_driver_sql(
            "insert into timbangan_jenis values "
            "('GABAH_BASAH','MASUK',1,0), ('BEKATUL','KELUAR',0,1), "
            "('BERAS_PK','MASUK',0,1)"
        )
        with Operations.context(MigrationContext.configure(conn)):
            modul.upgrade()

        hasil = dict(
            (k, (bool(r), bool(c)))
            for k, r, c in conn.exec_driver_sql(
                "select kode, rahasia, cetak_bukti from timbangan_jenis"
            ).all()
        )

    assert hasil["GABAH_BASAH"] == (True, True)    # bukti tetap dicetak
    assert hasil["BEKATUL"] == (True, True)        # selisih tidak lagi tercetak
    assert hasil["BERAS_PK"] == (False, True)      # PK tidak tersentuh
