from fastapi import APIRouter,Depends,Request
from pydantic import BaseModel,ConfigDict
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/pengiriman-ui',tags=['Pengiriman UI v1'])
@router.get('/formulir')
async def formulir(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db)
class Isian(BaseModel):
    model_config=ConfigDict(extra='forbid',str_max_length=200)
    berat_kg:str=''
    nomor_polisi:str=''
@router.post('/periksa-isian')
async def periksa_isian(raw:Isian,request:Request,akun=Depends(butuh_akun)):
    return await controllers.periksa(request,akun,raw.model_dump())
