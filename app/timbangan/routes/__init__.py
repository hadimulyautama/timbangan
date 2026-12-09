"""Perakitan seluruh rute modul Timbangan menjadi satu router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.timbangan import setelan
from app.timbangan.db import sesi_db
from app.timbangan.routes import auth, laporan, master, pos, printer, transaksi


async def _muat_setelan(request: Request):
    """Setelan & jumlah tiket terbuka, tersedia untuk setiap halaman."""
    path = request.url.path
    if request.method=='GET' and path.startswith('/timbangan/transaksi/') and path.removeprefix('/timbangan/transaksi/').isdigit() and request.query_params.get('mode')!='native' and not any(k in request.query_params for k in ('err','ok')):
        from app.timbangan.detail.presentation.controllers import siap
        if siap():return
    # The standalone React shell owns its navigation through the JSON API.
    # Authenticate normally, but do not calculate legacy HTML metadata first.
    if path == "/timbangan/tiket" and request.query_params.get("tab") == "partai" and request.query_params.get("mode") != "native":
        from app.timbangan.antrean.presentation.controllers import siap
        if siap():return
    # Kanal mesin tidak merender navigasi. Membaca setelan dan menghitung
    # tiket di sini hanya membuka transaksi sebelum stream dipasang.
    if path.endswith(("/aliran", "/keadaan", "/acuan", "/kiriman/sesi")):
        return
    # Lepaskan koneksi sebelum dependency autentikasi mengambil sesinya.
    # Menahan sesi yield get_db di sini membuat seluruh pool penuh oleh
    # permintaan yang masing-masing menunggu koneksi kedua untuk login.
    async with sesi_db() as db:
        await _baca_navigasi(request, db)


async def _baca_navigasi(request, db):
    await setelan.muat_ke_permintaan(request, db)

    # Dipakai bilah navigasi bawah. Truk yang sedang menunggu adalah hal
    # paling mendesak di pos timbang — angkanya harus terlihat dari mana pun,
    # bukan hanya saat petugas kebetulan membuka beranda.
    from sqlalchemy import func, select

    from app.timbangan.models import TIKET_TERBUKA, TRX_AKTIF, TimbanganTransaksi
    try:
        request.state.jumlah_tiket = (await db.execute(
            select(func.count(TimbanganTransaksi.id)).where(
                TimbanganTransaksi.status_tiket == TIKET_TERBUKA,
                TimbanganTransaksi.status_transaksi == TRX_AKTIF,
            )
        )).scalar_one()
    except Exception:
        request.state.jumlah_tiket = 0


router = APIRouter(dependencies=[Depends(_muat_setelan)])
# Urutan penting: rute berpola tetap (auth, laporan, master) didaftarkan lebih
# dulu agar tidak tertangkap pola dinamis seperti /pilih/{arah}.
router.include_router(auth.router)
router.include_router(laporan.router)
router.include_router(master.router)
router.include_router(printer.router)
router.include_router(transaksi.router)
router.include_router(pos.router)

__all__ = ["router"]
