from fastapi import APIRouter,Depends,Request
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/barang-masuk',tags=['Barang Masuk UI v1'])
@router.get('/pilihan')
async def pilihan(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.baca(request,akun,db)
@router.get('/formulir/{kind}')
async def formulir(kind:str,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.baca(request,akun,db,kind.upper())

@router.get('/detail/{ident}')
async def detail(ident:int,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.detail(request,akun,db,ident)

from pydantic import BaseModel,ConfigDict
class Isian(BaseModel):
    model_config=ConfigDict(extra='forbid',str_max_length=200)
    berat_kg:str=''
    tara_per_karung_kg:str=''
    berat_acuan_kg:str=''
    jumlah_karung:str=''
    nomor_polisi:str=''
@router.post('/periksa-isian')
async def periksa_isian(raw:Isian,request:Request,akun=Depends(butuh_akun)):
    from .controllers import periksa_isian as periksa
    return await periksa(request,akun,raw.model_dump())
