"""Versioned read endpoints; canonical session remains the authorization owner."""
from fastapi import APIRouter,Depends,Request
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix="/timbangan/api/v1",tags=["Catatan Timbang v1"])
@router.get("/riwayat")
async def riwayat(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.riwayat(request,akun,db)

@router.get('/antrean/truk')
async def truk(request:Request,halaman:str='1',batas:str='20',q:str='',kegiatan:str='',akun=Depends(butuh_akun)):
    return await controllers.truk(request,akun,halaman,batas,q,kegiatan)
