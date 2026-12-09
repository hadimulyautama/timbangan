from fastapi import APIRouter,Depends,Request
from app.config import settings
from app.timbangan.security import butuh_admin
from app.timbangan.db import hari_ini
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.rekap.persistence.repositories import Rekap
from . import controllers

router=APIRouter(prefix='/timbangan/api/v1/rekap',tags=['Rekap v1'])
@router.get('/konteks')
async def konteks(request:Request,akun=Depends(butuh_admin)):
    from app.timbangan.web import VERSI
    return await controllers.konteks(request,actor(akun),hari_ini(),settings.app_timezone,VERSI)
@router.get('')
async def baca(request:Request,dari:str='',sampai:str='',akun=Depends(butuh_admin)):
    return await controllers.baca(request,actor(akun),Rekap(),dari,sampai,1,20,hari_ini())
@router.get('/selisih')
async def selisih(request:Request,dari:str='',sampai:str='',halaman:str='1',batas:str='20',akun=Depends(butuh_admin)):
    return await controllers.baca(request,actor(akun),Rekap(),dari,sampai,halaman,batas,hari_ini(),daftar=True)
