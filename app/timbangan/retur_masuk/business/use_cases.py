"""Read-only UI projection, not a second writer or a calculation engine."""
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan import service,logic
from app.timbangan.security import butuh_akun
from app.timbangan.business.services.legacy_session import actor,scope
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.antrean.business.services import SesiBerubah
from ..persistence import repositories

async def baca(request, akun, db, kind=None, *, version="", direction=logic.RETUR_MASUK):
    stamp = scope(request, actor(akun))
    if request.headers.get('x-teraflow-scope') not in (None, stamp):
        raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    failure = None
    try:
        raw, reader = await repositories.formulir(db, akun, kind, direction=direction)
    except (SQLAlchemyError, service.LayananError) as exc:
        failure = exc
    current = await butuh_akun(request)
    if scope(request, actor(current)) != stamp:
        raise SesiBerubah('Sesi berubah. Periksa sesi sebelum melanjutkan.')
    if failure is not None:
        raise failure
    model={'context':{**konteks(actor(current),scope=stamp,zona=settings.app_timezone,versi=version),
             'perangkat':current.perangkat_kode or '—'},'raw':raw,'kind':kind,
             'settings':raw['settings']}
    return model, reader
