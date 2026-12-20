from urllib.parse import urlencode
from app.config import settings
from app.timbangan.security import butuh_akun
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.business.services.legacy_session import actor,scope
from app.timbangan.antrean.business.services import SesiBerubah
from app.timbangan.operator.business.navigation import kembali_truk
from ..persistence.repositories import read
from .native_context import build
from .services import supported_context,project

async def form(request,akun,db,ident,version):
    stamp=scope(request,actor(akun))
    if request.headers.get('x-teraflow-scope') not in (None,stamp):raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    b,reader=await read(db,akun,ident)
    current=await butuh_akun(request)
    if scope(request,actor(current))!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    data=dict(konteks(actor(current),scope=stamp,zona=settings.app_timezone,versi=version),contract=1,formulir=None,redirect=None)
    back=kembali_truk(request.query_params.get('kembali','')) or '/timbangan/tiket'
    if b is None:
        data['redirect']='/timbangan/tiket?'+urlencode({'err':'Tiket tidak ditemukan.'});return data,reader
    if not await supported_context(db,b.trx):
        data['redirect']=f'/timbangan/tiket/{ident}?'+urlencode({'mode':'native','kembali':back});return data,reader
    ctx=await build(request,current,db,b)
    fresh=await butuh_akun(request)
    if scope(request,actor(fresh))!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    data['formulir']=project(ctx,ctx['kembali'] if b.trx.arah=='BEBAS' else back)
    return data,reader
