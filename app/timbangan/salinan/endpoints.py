"""Pintu salinan dan perintah akun untuk PadiFlow. Token dan perusahaan diperiksa `layanan`.

Tidak melewati sakelar integrasi: akun, akses, dan riwayat tiket tetap harus
sama di kedua aplikasi walau transaksinya sedang berjalan mandiri.
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import Field

from app.timbangan.db import sesi_db
from app.timbangan.klaim.presentation.endpoints import TIDAK_DISIMPAN, Isian, layanan
from app.timbangan.salinan import inti, services
from app.timbangan.salinan.aturan import AWALAN, KIRIM

router = APIRouter(prefix="/internal/v1", tags=["Salinan internal v1"], dependencies=[Depends(layanan)])


class Halaman(Isian):
    sesudah: tuple[int, str, str] = (0, "", "{}")


class PerintahAkun(Isian):
    kunci: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    sasaran: Literal["profil", "akun", "mandiri", "pengguna"]
    nilai: int = Field(ge=1, le=2147483647, strict=True)
    putus_sesi: bool = False
    aktifkan: bool = False
    sandi_hash: str | None = Field(default=None, min_length=20, max_length=255)
    pelaku: str | None = Field(default=None, max_length=120)


@router.post("/salinan/perubahan")
async def perubahan(isian: Halaman):
    async with sesi_db() as db:
        return JSONResponse(await inti.perubahan(db, AWALAN, KIRIM, list(isian.sesudah)), headers=TIDAK_DISIMPAN)


@router.get("/salinan/ringkasan")
async def ringkasan():
    async with sesi_db() as db:
        return JSONResponse({"kontrak": inti.KONTRAK, "tabel": await inti.ringkasan(db, KIRIM)}, headers=TIDAK_DISIMPAN)


@router.post("/akun/perintah")
async def perintah_akun(isian: PerintahAkun):
    async with sesi_db() as db:
        return JSONResponse(await services.perintah_akun(db, **isian.model_dump()), headers=TIDAK_DISIMPAN)
