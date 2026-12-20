"""Authenticated GET adapter; Native readers and session remain canonical."""
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan import versi
from app.timbangan.security import butuh_akun
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.antrean.presentation.controllers import scope, respons
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.pengaturan.business.sistem import proyeksi

async def baca(request, akun, db):
    if request.query_params:
        return respons({"code": "INVALID_QUERY", "message": "Sistem dibaca dari sesi, bukan parameter."}, 422)
    expected = scope(request, actor(akun))
    identity = (akun.id, akun.role)
    supplied = request.headers.get("x-teraflow-scope")
    if supplied and supplied != expected:
        return respons({"code": "SESSION_CHANGED", "message": "Sesi berubah. Muat ulang pengaturan."}, 409)
    # Lazy reuse avoids a module-load cycle with the Native route. These are
    # the same masked/status and company-document readers used there.
    from app.timbangan.routes.master import _parameter_bukti, _parameter_sesi
    try:
        bukti = await _parameter_bukti(db)
        version = await versi.info()
        current = await butuh_akun(request)
    except (SQLAlchemyError, ValueError):
        return respons({"code": "READ_UNAVAILABLE", "message": "Sistem belum dapat dibaca. Coba lagi."}, 503)
    if (current.id, current.role) != identity or scope(request, actor(current)) != expected:
        return respons({"code": "SESSION_CHANGED", "message": "Sesi berubah. Muat ulang pengaturan."}, 409)
    data = proyeksi(bukti, _parameter_sesi() if current.is_admin else [], version,
                    admin=current.is_admin, super_admin=current.is_super)
    return respons({**konteks(actor(current), scope=expected, zona=settings.app_timezone, versi=version["versi"]),
                    "perangkat": current.perangkat_kode or "—", **data})
