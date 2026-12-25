"""Alamat internal tiket untuk PadiFlow. Bukan untuk peramban petugas.

Aktif hanya bila `TERAFLOW_INTERNAL_TOKEN` disetel. Perusahaan dan ruang data
wajib cocok tanpa pengecualian pemanggil lama: alamat ini baru, jadi tak ada
pemanggil lama yang perlu ditampung.
"""
from __future__ import annotations

import hmac
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.config import settings
from app.timbangan.db import sesi_db
from app.timbangan.klaim.business import services
from hmu_identitas.produk import ProdukDitolak, integrasi_lokal
from hmu_identitas.ruang_data import RuangData

TIDAK_DISIMPAN = {"Cache-Control": "private, no-store"}


async def layanan(request: Request, x_internal_token: str | None = Header(default=None)) -> None:
    if not settings.internal_api_token:
        raise HTTPException(404, "API internal tidak aktif.")
    if not x_internal_token or not hmac.compare_digest(x_internal_token.encode(), settings.internal_api_token.encode()):
        raise HTTPException(403, "Token internal tidak valid.")
    ruang = RuangData.lingkungan()
    if ruang and (request.headers.get("x-hmu-company") != str(ruang.company_id)
                  or request.headers.get("x-hmu-ruang") != ruang.ruang_id):
        raise HTTPException(403, "Sambungan PadiFlow–TeraFlow berbeda perusahaan. Hubungi pengelola sistem.")


async def terintegrasi() -> None:
    """Klaim baru dan salinan hanya saat integrasi menyala.

    Memastikan dan melepas klaim TIDAK melewati pintu ini: pemakaian yang
    terlanjur dibuka harus bisa diselesaikan walau sakelarnya baru dimatikan.
    """
    async with sesi_db() as db:
        try:
            await integrasi_lokal(db)
        except ProdukDitolak as e:
            raise HTTPException(403, str(e)) from e


router = APIRouter(prefix="/internal/v1", tags=["Tiket internal v1"], dependencies=[Depends(layanan)])

TiketId = Annotated[int, Path(ge=1, le=2147483647)]
Kunci = Annotated[str, Path(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]


class Isian(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Pelaku(Isian):
    id: int = Field(ge=1, strict=True)
    nama: str | None = Field(default=None, max_length=120)


class AjukanKlaim(Isian):
    pelaku: Pelaku | None = None
    kunci: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    pemakai: Literal[services.PEMAKAI]
    versi: int = Field(ge=1, strict=True)


class Pemakaian(Isian):
    kunci: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    tiket_id: int = Field(ge=1, le=2147483647, strict=True)
    pemakai: Literal[services.PEMAKAI]
    keadaan: Literal["dipegang", "tercatat", "dilepas"]
    acuan: str | None = Field(default=None, max_length=64)
    alasan: str | None = Field(default=None, max_length=500)
    rincian: dict | None = None
    pelaku: Pelaku | None = None


class Laporan(Isian):
    baris: list[Pemakaian] = Field(max_length=200)
    hidup: int | None = Field(default=None, ge=0, strict=True)


class Tercatat(Isian):
    acuan: str = Field(min_length=1, max_length=64)


class Lepas(Isian):
    alasan: str = Field(min_length=3, max_length=500)


async def _jalankan(fn) -> JSONResponse:
    async with sesi_db() as db:
        try:
            return JSONResponse(await fn(db), headers=TIDAK_DISIMPAN)
        except services.Tolak as e:
            return JSONResponse({"kode": e.kode, "pesan": e.pesan, **e.rincian}, status_code=e.status,
                                headers=TIDAK_DISIMPAN)


@router.get("/tiket/perubahan", dependencies=[Depends(terintegrasi)])
async def perubahan(sesudah: str = Query(default="", max_length=32), batas: int = Query(default=100, ge=1, le=200)):
    return await _jalankan(lambda db: services.perubahan(db, sesudah=sesudah, batas=batas))


@router.get("/tiket/{tid}", dependencies=[Depends(terintegrasi)])
async def tiket(tid: TiketId):
    return await _jalankan(lambda db: services.baca_tiket(db, tid))


@router.post("/tiket/{tid}/klaim", dependencies=[Depends(terintegrasi)])
async def ajukan(tid: TiketId, isian: AjukanKlaim):
    return await _jalankan(lambda db: services.ajukan(db, tid=tid, kunci=isian.kunci, pemakai=isian.pemakai,
                                                      versi=isian.versi,
                                                      pelaku=isian.pelaku.model_dump() if isian.pelaku else None))


@router.post("/klaim/{kunci}/tercatat")
async def tercatat(kunci: Kunci, isian: Tercatat):
    return await _jalankan(lambda db: services.pastikan_tercatat(db, kunci=kunci, acuan=isian.acuan))


@router.post("/klaim/{kunci}/lepas")
async def lepas(kunci: Kunci, isian: Lepas):
    return await _jalankan(lambda db: services.lepas(db, kunci=kunci, alasan=isian.alasan))


@router.get("/sambungan")
async def sambungan():
    return await _jalankan(services.sambungan)


@router.get("/pemakaian")
async def daftar_hidup(sesudah: str = Query(default="", max_length=64), batas: int = Query(default=1000, ge=1, le=1000)):
    return await _jalankan(lambda db: services.daftar_hidup(db, sesudah=sesudah, batas=batas))


@router.post("/pemakaian")
async def laporkan(isian: Laporan):
    return await _jalankan(lambda db: services.laporkan(db, baris=[b.model_dump() for b in isian.baris],
                                                       hidup=isian.hidup))
