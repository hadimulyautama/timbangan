from fastapi import APIRouter,Depends,Request
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/jasa-masuk',tags=['Barang Masuk Jasa UI v1'])
@router.get('/formulir/{kind}')
async def formulir(kind:str,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,kind.upper())
