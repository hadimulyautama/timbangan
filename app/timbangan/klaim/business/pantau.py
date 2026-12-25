"""Pemeriksa latar: salin pemakaian menjadi klaim, lalu adu dua penjaga.

Tidak pernah dipanggil dari permintaan petugas dan tidak mengunci tiket.
Kegagalannya hanya tercatat di log; penimbangan tidak ikut berhenti.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.timbangan import tautan_produksi
from app.timbangan.db import sesi_db
from app.timbangan.klaim.business import penjaga
from app.timbangan.klaim.persistence import dao, pemakaian
from app.timbangan.klaim.persistence.models import KlaimTiket, SelisihPenjaga
from app.timbangan.models import TimbanganTransaksi

log = logging.getLogger("timbangan.klaim")

JEDA = 60
SEKALI = 25            # tiket per menit: 36.000 sehari, tanpa membebani pos
JEDA_ARSIP = 3600
JEDA_PUTARAN = 3600
_KUNCI = 20261225


@dataclass
class Keadaan:
    aktif: bool = False
    selesai: bool = False
    putaran: int = 0
    selisih: int = 0
    dikenal: int = 0
    galat: int = 0
    sampai: int | None = None      # nomor tiket terakhir yang diperiksa; menurun
    arsip_pada: float | None = None
    lanjut_pada: float = 0.0


K = Keadaan()


def ringkasan() -> str:
    """Untuk `/health`: jumlah saja, tanpa kode tiket."""
    if not K.aktif:
        return "mati"
    if K.selesai:
        return "penjaga=klaim; pemantau=selesai"
    return f"putaran={K.putaran}; selisih={K.selisih}; dikenal={K.dikenal}; galat={K.galat}"


async def selaraskan(db: AsyncSession, *, arsip: bool = False) -> bool:
    """→ False bila tabel PadiFlow tak ada atau proses lain sedang menyalin."""
    if not await db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": _KUNCI}):
        return False
    pakai = await pemakaian.susun(db, arsip=arsip)
    if pakai is None:
        return False
    await pemakaian.salin(db, pakai)
    ganda = dict(await pemakaian.ganda(db, pakai))
    await db.execute(update(SelisihPenjaga).where(
        SelisihPenjaga.tindakan == penjaga.GANDA, SelisihPenjaga.aktif,
        SelisihPenjaga.transaksi_id.not_in(list(ganda) or [0])).values(aktif=False))
    # Tiket yang dihapus permanen tak akan pernah diperiksa lagi.
    await db.execute(update(SelisihPenjaga).where(
        SelisihPenjaga.aktif, SelisihPenjaga.transaksi_id.not_in(select(TimbanganTransaksi.id))).values(aktif=False))
    for tid, rincian in ganda.items():
        await _catat(db, tid, penjaga.GANDA, lama=True, baru=True, sebab=penjaga.GANDA, rincian=rincian)
    await db.commit()
    return True


async def _putusan(db: AsyncSession, trx) -> tuple[dict, dict, list]:
    lama = await tautan_produksi.tertahan(db, trx)
    klaim = list((await db.scalars(select(KlaimTiket).where(KlaimTiket.transaksi_id == trx.id)
                                   .execution_options(populate_existing=True))).all())
    return lama, penjaga.tertahan(klaim, perjalanan_pk=bool(trx.pengiriman_pk_id)), klaim


async def _catat(db: AsyncSession, tid: int, tindakan: str, *, lama: bool, baru: bool, sebab: str,
                 rincian: str | None) -> None:
    q = insert(SelisihPenjaga).values(transaksi_id=tid, tindakan=tindakan, lama=lama, baru=baru, sebab=sebab,
                                      rincian=rincian)
    await db.execute(q.on_conflict_do_update(index_elements=["transaksi_id", "tindakan"], set_=dict(
        lama=lama, baru=baru, sebab=sebab, rincian=rincian, aktif=True, terakhir=func.now())))


async def periksa(db: AsyncSession, tid: int) -> dict[str, str]:
    """Adu dua penjaga atas satu tiket. → {tindakan: sebab} yang berbeda."""
    trx = await db.get(TimbanganTransaksi, tid)
    if trx is None:
        return {}
    lama, baru, klaim = await _putusan(db, trx)
    if lama != baru and await selaraskan(db):
        # Bisa saja PadiFlow baru menyimpan di antara penyalinan dan
        # pemeriksaan. Yang dicatat hanya beda yang masih ada sesudah disalin.
        lama, baru, klaim = await _putusan(db, trx)
    beda = {t: penjaga.sebab(t, lama=lama[t], klaim=klaim) for t in lama if lama[t] != baru[t]}
    await db.execute(update(SelisihPenjaga).where(
        SelisihPenjaga.transaksi_id == tid, SelisihPenjaga.tindakan != penjaga.GANDA, SelisihPenjaga.aktif,
        SelisihPenjaga.tindakan.not_in(list(beda) or [""])).values(aktif=False))
    acuan = ", ".join(f"{k.acuan or k.kunci} ({k.status})" for k in klaim) or None
    for tindakan, sebab in beda.items():
        await _catat(db, tid, tindakan, lama=lama[tindakan], baru=baru[tindakan], sebab=sebab, rincian=acuan)
        if sebab == penjaga.TAK_DIKENAL:
            log.warning("Penjaga tiket berbeda: tiket %s, %s, lama=%s baru=%s", tid, tindakan, lama[tindakan],
                        baru[tindakan])
    await db.commit()
    return beda


async def sekali() -> None:
    kini = time.monotonic()
    arsip = K.arsip_pada is None or kini - K.arsip_pada >= JEDA_ARSIP
    async with sesi_db() as db:
        if await dao.lengkap(db):
            K.aktif = K.selesai = True
            return
        if not await selaraskan(db, arsip=arsip):
            return
        K.aktif = True
        if arsip:
            K.arsip_pada = kini
        if kini >= K.lanjut_pada:
            q = select(TimbanganTransaksi.id).order_by(TimbanganTransaksi.id.desc()).limit(SEKALI)
            if K.sampai is not None:
                q = q.where(TimbanganTransaksi.id < K.sampai)
            nomor = list((await db.scalars(q)).all())
            for tid in nomor:
                K.sampai = tid
                try:
                    await periksa(db, tid)
                except Exception:
                    # Satu tiket bermasalah tidak boleh menahan sisanya.
                    await db.rollback()
                    K.galat += 1
                    log.exception("Pemeriksaan klaim tiket %s gagal", tid)
            if len(nomor) < SEKALI:
                K.putaran, K.sampai, K.lanjut_pada = K.putaran + 1, None, kini + JEDA_PUTARAN
        hitung = dict((await db.execute(select(SelisihPenjaga.sebab, func.count()).where(SelisihPenjaga.aktif)
                                        .group_by(SelisihPenjaga.sebab))).all())
        K.dikenal = hitung.pop(penjaga.PENERIMAAN_BATAL, 0) + hitung.pop(penjaga.RETUR_SELESAI, 0)
        K.selisih = sum(hitung.values())


async def pekerja() -> None:
    if not settings.klaim_pantau:
        return
    while True:
        # Tidur dulu: penyalaan server milik petugas, bukan milik pemeriksa.
        await asyncio.sleep(JEDA)
        try:
            await sekali()
        except asyncio.CancelledError:
            raise
        except Exception:
            K.galat += 1
            log.exception("Pemantau klaim gagal; dicoba lagi")
