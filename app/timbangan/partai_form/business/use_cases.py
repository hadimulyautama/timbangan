"""Session, rule snapshot and navigation policy belong to the server."""
from types import SimpleNamespace
from urllib.parse import urlencode
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan import service
from app.timbangan.security import butuh_akun
from app.timbangan.business.services.legacy_session import actor,scope
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.antrean.business.services import SesiBerubah,tujuan_kembali
from ..persistence import repositories

async def baca(request,akun,db,kind=None,ident=None,version=''):
    stamp=scope(request,actor(akun))
    if request.headers.get('x-teraflow-scope') not in (None,stamp):raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    error=None
    try:raw,reader=await repositories.formulir(db,akun,kind,ident)
    except (SQLAlchemyError,service.LayananError) as exc:error=exc
    current=await butuh_akun(request)
    if scope(request,actor(current))!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    if error:raise error
    back=tujuan_kembali(request.query_params.get('kembali','')) if ident else '/timbangan/pilih/MASUK?partai=1'
    state=raw['state'];ticket=raw.get('ticket')
    target=None
    if state=='missing':target='/timbangan/tiket?'+urlencode({'err':'Tiket tidak ditemukan.'})
    elif state=='native':target='/timbangan/partai/'+str(ident)+'?'+urlencode({'mode':'native','kembali':back})
    elif state=='partai' and ticket['status_tiket']!='TERBUKA':target='/timbangan/transaksi/'+str(ident)+'?'+urlencode({'kembali':back})
    if target:return dict(context=konteks(actor(current),scope=stamp,zona=settings.app_timezone,versi=version),target=target),reader
    rule=raw.get('rule')
    if ticket:
        rule=service.aturan_dari_snapshot(SimpleNamespace(aturan_snapshot=ticket['aturan_snapshot'])) or await service.aturan_untuk(db,ticket['jenis_kode'])
        # Recheck the linked actor after a fallback rule read as well.
        fresh=await butuh_akun(request)
        if scope(request,actor(fresh))!=stamp:raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    return dict(context=konteks(actor(current),scope=stamp,zona=settings.app_timezone,versi=version),
        raw=raw,rule=rule,kunci=repositories.key(),back=back,ident=ident),reader
