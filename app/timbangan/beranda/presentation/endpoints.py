from fastapi import APIRouter, Depends, Request
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1',tags=['Beranda v1'])
@router.get('/beranda')
async def beranda(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.baca(request,akun,db)
