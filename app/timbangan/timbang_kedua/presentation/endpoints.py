from fastapi import APIRouter,Depends,Request,Path
from app.timbangan.security import butuh_akun
from app.timbangan.db import get_db
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/timbang-kedua',tags=['Second weighing v1'])
@router.get('/{ident}')
async def form(request:Request,ident:int=Path(ge=1,le=2147483647),akun=Depends(butuh_akun),db=Depends(get_db)):
    return await controllers.form(request,akun,db,ident)
