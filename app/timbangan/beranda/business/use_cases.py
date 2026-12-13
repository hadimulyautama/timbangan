"""Read-only Home use case. Session revocation wins over data or read failure."""
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.antrean.presentation.controllers import scope
from app.timbangan.antrean.business.services import SesiBerubah
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.security import butuh_akun
from app.timbangan.web import VERSI
from ..persistence import repositories
from .services import project

async def baca(request, akun, db):
    stamp=scope(request,actor(akun))
    if request.headers.get('x-teraflow-scope') not in (None,stamp):
        raise SesiBerubah('Sesi berubah. Muat ulang Beranda.')
    failure=None
    try:ctx,master=await repositories.baca(db,akun)
    except SQLAlchemyError as exc:failure=exc
    current=await butuh_akun(request)
    if scope(request,actor(current))!=stamp:raise SesiBerubah('Sesi berubah. Muat ulang Beranda.')
    if failure is not None:raise failure
    return {**konteks(actor(current),scope=stamp,zona=settings.app_timezone,versi=VERSI),
            'perangkat':current.perangkat_kode or 'belum diberi kode',**project(ctx)}, 'laravel-rust-master/native' if master is not None else 'native'
