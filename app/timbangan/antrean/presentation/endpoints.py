from fastapi import APIRouter, Depends, Request
from app.timbangan.security import butuh_akun
from . import controllers
from app.timbangan.web import ARAH_LABEL
from app.timbangan.antrean.business.services import Actor
from app.timbangan.antrean.persistence.repositories import Antrean
# Composition/auth adapter only: ORM identity does not enter business services.
def actor(akun):return Actor(akun.id,akun.nama,akun.role,akun.role_label,akun.is_admin)
router=APIRouter(prefix='/timbangan/api/v1/antrean',tags=['Antrean v1'])
@router.get('/konteks')
async def konteks(request:Request,akun=Depends(butuh_akun)):
    return await controllers.konteks(request,actor(akun))
@router.get('/partai')
async def daftar(request:Request,halaman:str='1',batas:str='20',q:str='',akun=Depends(butuh_akun)):
    return await controllers.daftar(request,actor(akun),halaman,batas,q,Antrean(),{**ARAH_LABEL,'JASA':'Barang masuk jasa · Titipan jasa giling'})
