from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan import service
from app.timbangan.security import butuh_akun
from app.timbangan.business.services.legacy_session import actor,scope
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.antrean.business.services import SesiBerubah
from ..persistence import repositories

async def baca(request,akun,db,*,version=''):
    stamp=scope(request,actor(akun))
    if request.headers.get('x-teraflow-scope')not in(None,stamp):raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    result=None;failure=None
    try:result=await repositories.formulir(db,akun)
    except (SQLAlchemyError,ValueError,service.LayananError)as exc:failure=exc
    current=await butuh_akun(request)
    if scope(request,actor(current))!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    if failure is not None:raise failure
    raw,reader=result
    return dict(context={**konteks(actor(current),scope=stamp,zona=settings.app_timezone,versi=version),'perangkat':current.perangkat_kode or'—'},raw=raw,settings=getattr(request.state,'setelan',None)or{}),reader

async def periksa(request,akun,raw):
    # Same authoritative backend helpers; never a client-side formula/writer.
    from app.timbangan.barang_masuk.business.services import periksa as canonical
    stamp=scope(request,actor(akun))
    if request.headers.get('x-teraflow-scope')!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    result=canonical(raw)
    current=await butuh_akun(request)
    if scope(request,actor(current))!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    return dict(contract=1,scope=stamp,**result)
