from fastapi import APIRouter,Depends,Request
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/retur-masuk',tags=['Retur Masuk UI v1'])
@router.get('/formulir/{kind}')
async def formulir(kind:str,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,kind.upper())

@router.get("/pilihan")
async def pilihan(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db)

# Fixed server direction; query parameters never choose the ownership policy.
from app.timbangan import logic
router_keluar=APIRouter(prefix='/timbangan/api/v1/retur-keluar',tags=['Retur Keluar UI v1'])
@router_keluar.get('/formulir/{kind}')
async def formulir_keluar(kind:str,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,kind.upper(),direction=logic.RETUR_KELUAR)

@router_keluar.get('/pilihan')
async def pilihan_keluar(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,direction=logic.RETUR_KELUAR)
