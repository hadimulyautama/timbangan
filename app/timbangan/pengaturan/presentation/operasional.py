"""Controller GET sesi existing; bukan host/issuer integrasi atau endpoint tulis."""
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan import web
from app.timbangan.security import butuh_akun
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.antrean.presentation.controllers import scope,respons
from app.timbangan.antrean.business.use_cases import konteks
from ..business.operasional import read
from ..persistence.operasional import NativeReader

async def baca(request,akun,db):
    if request.query_params:
        return respons({"code":"INVALID_QUERY","message":"Parameter dibaca dari sesi, bukan parameter URL."},422)
    expected=scope(request,actor(akun));identity=(akun.id,akun.role)
    supplied=request.headers.get("x-teraflow-scope")
    if supplied and supplied!=expected:
        return respons({"code":"SESSION_CHANGED","message":"Sesi berubah. Muat ulang pengaturan."},409)
    try:
        data=await read(NativeReader(db),editable=akun.is_super,admin=akun.is_admin)
        current=await butuh_akun(request)
    except (SQLAlchemyError,ValueError,TypeError):
        return respons({"code":"READ_UNAVAILABLE","message":"Parameter operasional belum dapat dibaca. Coba lagi."},503)
    if (current.id,current.role)!=identity or scope(request,actor(current))!=expected:
        return respons({"code":"SESSION_CHANGED","message":"Sesi berubah. Muat ulang pengaturan."},409)
    return respons({**konteks(actor(current),scope=expected,zona=settings.app_timezone,versi=web.VERSI),
                    "perangkat":current.perangkat_kode or "—",**data})
