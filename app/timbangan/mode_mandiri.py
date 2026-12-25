"""Pengiriman yang diselesaikan TeraFlow sendiri saat integrasi dimatikan.

Penentunya HANYA sakelar per perusahaan (`hmu_company_integrations`), sakelar
yang sama dengan gerbang API di `klien_produksi`. PadiFlow yang sedang tak
terjangkau BUKAN mode mandiri: saat terintegrasi muatan tetap milik PadiFlow,
dan gangguan jaringan tidak boleh diam-diam menggantinya dengan ketikan.

Yang diisi petugas di sini jumlah karung dan taranya, yaitu yang diperlukan
untuk menghitung berat barang. Isi muatan per pelanggan, stok, dan verifikasi
tetap urusan PadiFlow dan tidak ditiru.
"""
from __future__ import annotations

from sqlalchemy import select

from app.timbangan import logic
from hmu_core import IntegrasiProdukPerusahaan
from hmu_identitas.produk import INTEGRASI
from hmu_identitas.ruang_data import RuangData

KARUNG = 'karung'
CURAH = 'curah'
PESAN_MODE_BERUBAH = ('Integrasi PadiFlow baru diaktifkan, jadi karung dan tara mengikuti '
                      'muatan PadiFlow. Buka ulang tiket sebelum menyelesaikan.')
PESAN_PERJALANAN_PK = ('Integrasi PadiFlow tidak aktif, jadi muatan perjalanan PK tidak bisa dibaca. '
                       'Timbang lewat Transfer Internal biasa, tanpa memilih perjalanan.')


async def aktif(db) -> bool:
    ruang = RuangData.lingkungan()
    if ruang is None:
        return False  # pengembangan tanpa perusahaan: tak ada sakelar yang bisa dibaca
    with db.no_autoflush:
        nyala = await db.scalar(select(IntegrasiProdukPerusahaan.aktif).where(
            IntegrasiProdukPerusahaan.company_id == ruang.company_id,
            IntegrasiProdukPerusahaan.kode == INTEGRASI))
    return not nyala


async def pengiriman(db, trx) -> bool:
    """Benar bila tiket keluar ini diselesaikan dengan isian petugas.

    Tiket bersiklus atau yang sudah menyimpan cuplikan PadiFlow tetap memakai
    sumbernya: menggantinya dengan ketikan akan memutus bukti yang ada.
    """
    if (trx.arah != logic.KELUAR or trx.cara_timbang != 'DUA_KALI'
            or trx.pengiriman_pk_id or trx.pengiriman_snapshot):
        return False
    if not await aktif(db):
        return False
    from app.timbangan import siklus_pengiriman as cycle
    return not await cycle.binding(db, trx.id)


def muatan(trx, *, jumlah_karung: str, tara_per_karung_kg: str, curah: bool,
           selesai: bool = True):
    """Isian petugas → muatan. Tak ada angka kosong yang ditebak menjadi nol.

    Tara kosong ditolak saat menyelesaikan: nol diam-diam membuat berat barang
    lebih besar daripada kenyataannya. Nol yang memang diketik tetap diterima.
    """
    from app.timbangan import service
    from app.timbangan.business.services.legacy_input import _angka, _karung
    lama = trx.muatan[0] if trx.muatan else None
    karung_teks = str(jumlah_karung or '').strip()
    tara_teks = str(tara_per_karung_kg or '').strip()
    if curah:
        if karung_teks and _karung(karung_teks) != 0:
            raise service.LayananError(
                'Muatan curah tidak memakai jumlah karung. Kosongkan jumlah karung atau lepas tanda curah.')
        karung = tara = 0
    else:
        karung = _karung(karung_teks, lama.jumlah_karung if lama else 0)
        tara = _angka(tara_teks, float(lama.tara_per_karung_kg) if lama else 0)
        if selesai and not tara_teks and not (lama and lama.tara_per_karung_kg):
            raise service.LayananError(
                'Tara per karung belum diisi. Isi tara kemasannya, atau tandai muatan curah bila tanpa karung.')
    return [service.InputMuatan(
        jenis_kode=trx.jenis_kode, jumlah_karung=karung, tara_per_karung_kg=tara,
        berat_acuan_kg=float(lama.berat_acuan_kg or 0) if lama else 0,
        nomor_acuan=lama.nomor_acuan if lama else None,
        catatan=lama.catatan if lama else None)]
