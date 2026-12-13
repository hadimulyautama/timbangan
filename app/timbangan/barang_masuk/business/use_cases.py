"""Read-only UI projection, not a second writer or a calculation engine."""
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan import service
from app.timbangan.security import butuh_akun
from app.timbangan.business.services.legacy_session import actor,scope
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.antrean.business.services import SesiBerubah
from ..persistence import repositories

async def baca(request, akun, db, kind=None, *, version=""):
    stamp = scope(request, actor(akun))
    if request.headers.get('x-teraflow-scope') not in (None, stamp):
        raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    failure = None
    try:
        raw, master = await (repositories.formulir(db, akun, kind) if kind else repositories.pilihan(db, akun))
    except (SQLAlchemyError, service.LayananError) as exc:
        failure = exc
    current = await butuh_akun(request)
    if scope(request, actor(current)) != stamp:
        raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    if failure is not None:
        raise failure
    model={'context':{**konteks(actor(current),scope=stamp,zona=settings.app_timezone,versi=version),
             'perangkat':current.perangkat_kode or '—'},'raw':raw,'kind':kind,
             'settings':getattr(request.state,'setelan',None) or {}}
    return model, 'laravel-rust-master/native' if master is not None else 'native'

async def detail(request,akun,db,ident):
    from urllib.parse import urlencode
    from app.timbangan.detail.business.services import kembali
    from app.timbangan.detail.legacy import CanonicalPolicy
    stamp=scope(request,actor(akun))
    if request.headers.get('x-teraflow-scope') not in (None,stamp):raise SesiBerubah('Sesi berubah. Muat ulang rincian.')
    result=None;failure=None
    try:result=await repositories.detail(db,akun,ident,request.cookies.get('produksi_lihat'))
    except (SQLAlchemyError,service.LayananError) as exc:failure=exc
    current=await butuh_akun(request)
    if scope(request,actor(current))!=stamp:raise SesiBerubah('Sesi berubah. Muat ulang rincian.')
    if failure is not None:raise failure
    back=kembali(request.query_params.get('kembali',''),ident)
    native='/timbangan/transaksi/'+str(ident)+'?'+urlencode({'mode':'native','kembali':back,**{k:request.query_params[k] for k in ('ok','err') if k in request.query_params}})
    if result is None:return dict(contract=1,scope=stamp,state='native',ticket=None,native_href=native,back_href=back,actions=[])
    t=result['ticket'];permits=CanonicalPolicy().permits(t,actor(current),result['lock'])
    actions=[dict(label='Lanjutkan timbang kedua',href='/timbangan/tiket/'+str(ident)+'?'+urlencode({'kembali':back}))]
    if permits['correct']:actions.append(dict(label='Koreksi',href='/timbangan/transaksi/'+str(ident)+'/koreksi'))
    if permits['other']:actions.append(dict(label='Tindakan lainnya',href=native+'#tindakan'))
    return dict(contract=1,scope=stamp,state='detail',ticket=t,incoming=result['incoming'],native_href=native,back_href=back,actions=actions,lock_reason=permits['reason'])

async def periksa_isian(request,akun,raw):
    from .services import periksa
    stamp=scope(request,actor(akun))
    if request.headers.get('x-teraflow-scope') != stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    result=periksa(raw)
    current=await butuh_akun(request)
    if scope(request,actor(current))!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    return dict(contract=1,scope=stamp,**result)
