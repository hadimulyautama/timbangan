"""Menarik salinan PadiFlow, dan perintah akun dari Console PadiFlow."""
from __future__ import annotations

import asyncio
import logging
import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import database
from app.timbangan import klien_produksi
from app.timbangan.db import sesi_db
from app.timbangan.salinan import inti, models  # noqa: F401 — tabelnya harus terdaftar di metadata
from app.timbangan.salinan.aturan import AWALAN, KIRIM, SUMBER, TERIMA

log = logging.getLogger("timbangan.salinan")
# Satu baris per panggilan tiap dua detik akan menenggelamkan log lainnya.
logging.getLogger("httpx").setLevel(logging.WARNING)

JEDA, JEDA_COCOK = 2.0, 600.0


async def _ambil(sesudah: list) -> dict:
    return await klien_produksi._minta("POST", "/internal/salinan/perubahan", body={"sesudah": sesudah})


async def tarik() -> bool:
    return await inti.tarik(lambda: database.SessionLocal(), AWALAN, SUMBER, TERIMA, _ambil)


async def terpisah(db: AsyncSession) -> bool:
    return await inti.terpisah(db, AWALAN, SUMBER)


async def pekerja() -> None:
    dicocokkan, galat = 0.0, None
    while True:
        jeda = JEDA
        try:
            if klien_produksi.terkonfigurasi() and await tarik():
                if time.monotonic() - dicocokkan > JEDA_COCOK or not dicocokkan:
                    sana = await klien_produksi._minta("GET", "/internal/salinan/ringkasan")
                    await inti.cocokkan(lambda: database.SessionLocal(), AWALAN, SUMBER, TERIMA, sana["tabel"])
                    dicocokkan = time.monotonic()
            elif not dicocokkan:
                jeda = 10.0  # masih satu basis data: cukup sesekali memeriksa
            galat = None
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            # Sekali per sebab, supaya PadiFlow yang mati semalaman tidak
            # memenuhi log.
            if str(e) != galat:
                log.warning("Salinan dari PadiFlow tertunda: %s", e, exc_info=not isinstance(
                    e, klien_produksi.ProduksiTakTersedia))
            galat, jeda = str(e), 5.0
        await asyncio.sleep(jeda)


async def ringkasan_kesehatan() -> str:
    async with sesi_db() as db:
        return await inti.keadaan(db, AWALAN, SUMBER)


# ── Perintah akun dari Console ───────────────────────────────────────────

_SASARAN = {"profil": "id = :nilai", "akun": "akun_id = :nilai", "mandiri": "id = :nilai AND akun_id IS NULL",
            "pengguna": "(user_id = :nilai OR akun_id IN (SELECT id FROM produksi_akun WHERE user_id = :nilai))"}


async def perintah_akun(db: AsyncSession, *, kunci: str, sasaran: str, nilai: int, putus_sesi: bool, aktifkan: bool,
                        sandi_hash: str | None, pelaku: str | None) -> dict:
    """Putuskan sesi, aktifkan, atau ganti sandi. `kunci` yang sama dikerjakan sekali saja."""
    baru = await db.scalar(text("INSERT INTO timbangan_perintah (kunci, jenis) VALUES (:k, 'akun') "
                                "ON CONFLICT DO NOTHING RETURNING kunci"), {"k": kunci})
    if baru is None:
        return {"kontrak": 1, "sudah": True}
    isi = [*(["token_version = token_version + 1"] if putus_sesi else []), *(["status = 'aktif'"] if aktifkan else []),
           *(["password_hash = :sandi"] if sandi_hash else [])]
    n = 0
    if isi:
        n = (await db.execute(text(f"UPDATE timbangan_akun SET {', '.join(isi)} WHERE {_SASARAN[sasaran]}"),
                              {"nilai": nilai, **({"sandi": sandi_hash} if sandi_hash else {})})).rowcount
        from app.timbangan.service import catat_audit
        await catat_audit(db, akun=None, aksi="BANTUAN_CONSOLE", entitas="akun", entitas_id=nilai,
                          ringkasan=", ".join([*(["sesi diputus"] if putus_sesi else []),
                                               *(["diaktifkan"] if aktifkan else []),
                                               *(["sandi diganti"] if sandi_hash else [])])
                          + f" dari Console PadiFlow oleh {pelaku or 'petugas'}")
    await db.commit()
    return {"kontrak": 1, "sudah": False, "akun": n}


# ── Sandi akun bersama ───────────────────────────────────────────────────

async def ganti_sandi_bersama(db: AsyncSession, akun_id: int, versi: int, hash_baru: str) -> int:
    """Akun bersama milik PadiFlow: diganti di sana, lalu salinannya disegarkan."""
    from app.timbangan.service import LayananError
    try:
        jawab = await klien_produksi._minta("POST", f"/internal/akun/{akun_id}/sandi",
                                            body={"versi": versi, "hash": hash_baru})
    except klien_produksi.ProduksiTakTersedia as e:
        raise LayananError("Sandi belum diganti: PadiFlow belum bisa dihubungi. Coba lagi sebentar.") from e
    await tarik()
    return int(jawab["versi"])


async def catat_masuk_bersama(akun_id: int) -> None:
    try:
        await klien_produksi._minta("POST", f"/internal/akun/{akun_id}/sesi", body={"aksi": "masuk"})
    except klien_produksi.ProduksiTakTersedia as e:
        log.info("Waktu masuk akun %s belum tercatat di PadiFlow: %s", akun_id, e)


async def keluar_bersama(akun_id: int) -> bool:
    """Putuskan akun bersama di semua perangkat dan aplikasi. → False bila PadiFlow tidak terjangkau."""
    try:
        await klien_produksi._minta("POST", f"/internal/akun/{akun_id}/sesi", body={"aksi": "keluar"})
        await tarik()
        return True
    except klien_produksi.ProduksiTakTersedia as e:
        log.warning("Akun %s belum keluar di perangkat lain: %s", akun_id, e)
        return False


__all__ = ["KIRIM", "TERIMA", "tarik", "terpisah", "pekerja", "ringkasan_kesehatan", "perintah_akun",
           "ganti_sandi_bersama", "catat_masuk_bersama", "keluar_bersama"]
