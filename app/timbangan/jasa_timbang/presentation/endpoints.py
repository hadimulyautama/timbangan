from fastapi import APIRouter,Depends,Request
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/jasa-timbang',tags=['Jasa Timbang UI v1'])
@router.get('/formulir/{kind}')
async def formulir(kind:str,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,kind.upper())
@router.get('/pilihan')
async def pilihan(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db)

from app.timbangan.barang_masuk.presentation.endpoints import Isian as CommonIsian
class Isian(CommonIsian):
    jenis_kode:str='BEBAS'
    tara_lain_kg:str=''
    cara_timbang:str='DUA_KALI'
@router.post('/periksa-isian')
async def periksa_isian(raw:Isian,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.periksa_isian(request,akun,raw.model_dump(),db)
