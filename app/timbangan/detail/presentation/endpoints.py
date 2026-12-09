"""Auth/composition only. Canonical write rules remain the sole authority."""
from fastapi import APIRouter,Depends,Request
from app.timbangan.security import butuh_akun
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.detail.persistence.repositories import Detail
from app.timbangan.detail.legacy import CanonicalPolicy
from . import controllers
router=APIRouter(prefix='/timbangan/api/v1/detail',tags=['Detail v1'])

@router.get('')
async def baca(request:Request,id:str='',akun=Depends(butuh_akun)):
    a=actor(akun)
    return await controllers.baca(request,a,id,Detail(a),CanonicalPolicy())

router_v2=APIRouter(prefix='/timbangan/api/v2/detail',tags=['Detail v2'])
@router_v2.get('')
async def baca_v2(request:Request,id:str='',akun=Depends(butuh_akun)):
    a=actor(akun)
    return await controllers.baca(request,a,id,Detail(a,version=2),CanonicalPolicy(),version=2)

router_v3=APIRouter(prefix='/timbangan/api/v3/detail',tags=['Detail v3'])
@router_v3.get('')
async def baca_v3(request:Request,id:str='',akun=Depends(butuh_akun)):
    a=actor(akun)
    return await controllers.baca(request,a,id,Detail(a,version=3),CanonicalPolicy(),version=3)
