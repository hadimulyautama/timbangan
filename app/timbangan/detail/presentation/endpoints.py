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

router_pengiriman=APIRouter(prefix='/timbangan/api/v1/detail-pengiriman',tags=['Detail Pengiriman v1'])
@router_pengiriman.get('')
async def baca_pengiriman(request:Request,id:str='',akun=Depends(butuh_akun)):
    from app.timbangan.detail.persistence.repositories import Pengiriman
    from app.timbangan.detail.persistence.pengiriman_api import baca_terkonfigurasi
    from .status_identity import dari_sesi
    return await controllers.baca_pengiriman(request,actor(akun),id,Pengiriman(),baca_terkonfigurasi,dari_sesi(request,akun),CanonicalPolicy())

router_transfer=APIRouter(prefix='/timbangan/api/v1/detail-transfer',tags=['Detail Transfer v1'])
@router_transfer.get('')
async def baca_transfer(request:Request,id:str='',akun=Depends(butuh_akun)):
    from app.timbangan.detail.business.services import TransferActor
    a=actor(akun)
    return await controllers.baca_transfer(request,TransferActor(**vars(a),token_version=akun.token_version),id)

router_shipping_cycle=APIRouter(prefix='/timbangan/api/v1/detail-pengiriman-siklus',tags=['Detail Pengiriman Siklus v1'])
@router_shipping_cycle.get('')
async def baca_siklus(request:Request,id:str='',akun=Depends(butuh_akun)):
    from .linked_shipping import read
    return await read(request,akun,id)

linked_pk_router=APIRouter(prefix='/timbangan/api/v1')
@linked_pk_router.get('/detail-transfer-pk')
async def linked_pk_detail(request:Request,id:str,akun=Depends(butuh_akun)):
    from .linked_pk import read
    return await read(request,akun,id)

@linked_pk_router.get('/detail-retur-supplier')
async def supplier_return_detail(request:Request,id:str,akun=Depends(butuh_akun)):
    from .supplier_return import read
    return await read(request,akun,id)

@linked_pk_router.get('/detail-retur-pelanggan')
async def customer_return_detail(request:Request,id:str,akun=Depends(butuh_akun)):
    from .customer_return import read
    return await read(request,akun,id)
