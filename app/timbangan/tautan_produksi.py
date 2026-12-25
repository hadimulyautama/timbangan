"""Apakah sebuah tiket timbang sudah dipakai sistem penggilingan?

Jawabannya dari klaim yang diajukan dan dilaporkan PadiFlow lewat API
(`klaim/`). Tabel PadiFlow tidak pernah dibaca di sini: basis datanya lain.

Kenapa ini ada. Selama timbangan tak pernah melihat pemakaian tiketnya,
setiap tindakan besar di sini berjalan seolah tiketnya masih miliknya
sendiri — tiket dibatalkan padahal gabahnya sudah masuk stok, atau
komoditasnya diganti padahal batch gabahnya sudah ada. Temuan QA X-08 dan
T-12, 11 September 2026.

Pesan penolakannya menyebut KODE BATCH-nya. Penolakan yang hanya berkata
"tidak boleh" memindahkan pekerjaan mencari ke orang yang ditolak, dan
pekerjaan itu ada di aplikasi yang berbeda.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.timbangan.klaim.business import penjaga
from app.timbangan.klaim.persistence import dao
from app.timbangan.klaim.persistence.models import DIPEGANG


async def _klaim(db: AsyncSession, trx) -> list:
    """Semua klaim tiket ini, termasuk yang sudah dilepas."""
    return await dao.semua_klaim(db, trx.id) if getattr(trx, "id", None) else []


async def pastikan_retur_supplier(db: AsyncSession, trx, *, tindakan: str,
                                 termasuk_riwayat: bool = False) -> None:
    """Lindungi hubungan pengajuan retur tanpa menyamakannya dengan stok.

    Baris tiketnya dikunci dulu: PadiFlow mengunci baris yang sama saat
    mengajukan klaim, sehingga penghapusan dan penggantian identitas tidak
    berpapasan dengan penautan. Pembatalan tidak memanggil penjaga ini karena
    tidak memutus hubungannya. Hapus juga menjaga tiket penerimaan asal,
    termasuk yang penerimaan atau pengajuannya sudah dibatalkan.
    """
    if not getattr(trx, 'id', None):
        return
    await db.refresh(trx, with_for_update=True)
    tertaut = penjaga.bertaut(await _klaim(db, trx), termasuk_riwayat=termasuk_riwayat)
    if tertaut:
        from app.timbangan.service import LayananError
        kode = ', '.join(penjaga.sebutan(tertaut))
        hubungan = 'pengajuan Retur ke Supplier' if any(k.pemakai == 'retur_supplier' for k in tertaut) else 'penerimaan'
        raise LayananError(
            f'{tindakan} tidak bisa: tiket mempunyai hubungan {hubungan} PadiFlow ({kode}). '
            'Periksa catatannya melalui PadiFlow; '
            'hubungan tidak boleh diputus melalui koreksi atau penghapusan tiket.'
        )


async def pastikan_bebas_tautan(db: AsyncSession, trx, *, tindakan: str) -> None:
    """Tolak `tindakan` bila tiket ini sudah dicatat produksi.

    `tindakan` ditulis apa adanya di pesannya ("Membatalkan tiket ini",
    "Menghapus tiket ini") supaya kalimatnya berbunyi seperti jawaban atas apa
    yang baru saja ditekan orangnya, bukan seperti kode galat.
    """
    from app.timbangan.service import LayananError

    # Penerimaan PadiFlow mengunci tiket yang sama. Pertahankan kunci sampai
    # tindakan selesai agar penerimaan tidak menyelinap setelah pemeriksaan.
    await db.refresh(trx, with_for_update=True)
    if getattr(trx,'pengiriman_pk_id',None):
        raise LayananError(tindakan+' tidak bisa dilakukan terpisah: tiket terhubung ke perjalanan PK PadiFlow. Periksa muatan dan jejak perjalanan.')
    kode = penjaga.sebutan(penjaga.menahan(await _klaim(db, trx)))
    if not kode:
        return
    raise LayananError(
        f"{tindakan} tidak bisa: tiket ini sudah dicatat produksi sebagai "
        f"{', '.join(kode)} — minta produksi melepas tautannya dulu."
    )


async def produk_tertaut(db: AsyncSession, trx) -> list[str]:
    """Penerimaan produk jadi, tetap berlaku sesudah stoknya habis atau masuk silo."""
    return penjaga.sebutan([k for k in penjaga.menahan(await _klaim(db, trx)) if (k.rincian or {}).get("produk")])


async def retur_supplier_curah(db: AsyncSession, trx) -> bool:
    """Karung tidak wajib hanya pada pengajuan resmi yang seluruhnya kg.

    Arah dan jenis tiket saja tidak membuktikan barangnya curah. Yang dipakai
    pernyataan PadiFlow di klaimnya, bukan isian petugas. Campuran kemasan,
    pengajuan batal, supplier berbeda, atau tanpa integrasi tetap memakai
    penjaga jumlah karung biasa.
    """
    if (getattr(trx, 'arah', None) != 'RETUR_KELUAR'
            or getattr(trx, 'jenis_kode', None) != 'RETUR_SUPPLIER'):
        return False
    return any(k.status == DIPEGANG and k.pemakai == 'retur_supplier' and (k.rincian or {}).get('curah') is True
               and k.rincian.get('supplier_id') == trx.supplier_id for k in await _klaim(db, trx))
