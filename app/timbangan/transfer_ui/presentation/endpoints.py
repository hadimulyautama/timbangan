from fastapi import APIRouter,Depends,Request
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from app.timbangan.barang_masuk.presentation.endpoints import Isian as CommonIsian
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/transfer-ui',tags=['Transfer Internal UI v1'])
@router.get('/formulir/{kind}')
async def formulir(kind:str,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,kind.upper())
@router.get('/pilihan')
async def pilihan(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db)
class Isian(CommonIsian):
    jenis_kode:str='TRANSFER'
    transfer_asal:str=''
    transfer_tujuan:str=''
@router.post('/periksa-isian')
async def periksa_isian(raw:Isian,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.periksa_isian(request,akun,raw.model_dump(),db)
