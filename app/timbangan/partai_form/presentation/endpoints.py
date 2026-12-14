from fastapi import APIRouter,Depends,Request,Path
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/partai-form',tags=['Partai Form UI v1'])
@router.get('/baru/{kind}')
async def baru(kind:str,request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,kind=kind.upper())
@router.get('/lanjut/{ident}')
async def lanjut(request:Request,ident:int=Path(ge=1,le=2147483647),akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.formulir(request,akun,db,ident=ident)
