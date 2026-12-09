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
