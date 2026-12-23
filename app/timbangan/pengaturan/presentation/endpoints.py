from sqlalchemy.exc import SQLAlchemyError
from fastapi import APIRouter, Depends, Request
from app.config import settings
from app.timbangan.security import butuh_akun, ada_super_aktif
from app.timbangan.db import get_db
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.antrean.presentation.controllers import scope, respons
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.pengaturan.business.services import kategori_untuk
from app.timbangan import versi

router = APIRouter(prefix="/timbangan/api/v1/pengaturan", tags=["Pengaturan v1"])

@router.get("/katalog")
async def katalog(request: Request, akun=Depends(butuh_akun), db=Depends(get_db)):
    current = actor(akun)
    actual_scope = scope(request, current)
    expected = request.headers.get("x-teraflow-scope")
    if expected and expected != actual_scope:
        return respons({"code": "SESSION_CHANGED", "message": "Sesi berubah. Muat ulang pengaturan."}, 409)
    try:
        kelola = akun.is_super or (akun.is_admin and not await ada_super_aktif(db))
        version = await versi.info()
    except SQLAlchemyError:
        return respons({"code": "READ_UNAVAILABLE", "message": "Pengaturan belum dapat dibaca. Coba lagi."}, 503)
    data = konteks(current, scope=actual_scope, zona=settings.app_timezone, versi=version["versi"])
    return respons({**data, "perangkat": akun.perangkat_kode or "—",
                    "kategori": [{k: row[k] for k in ("kode", "nama", "ket")}
                                 for row in kategori_untuk(admin=akun.is_admin, kelola=kelola)],
                    "skema": ({"keadaan": version["keadaan"], "revisi": version["revisi"], "head": version["head"]}
                              if akun.is_admin else None)})

@router.get("/akun")
async def akun_saya(request:Request,akun=Depends(butuh_akun)):
    from .akun import baca
    return await baca(request,akun)

@router.get("/sistem")
async def sistem(request: Request, akun=Depends(butuh_akun), db=Depends(get_db)):
    from .sistem import baca
    return await baca(request, akun, db)

@router.get("/operasional")
async def operasional(request:Request,akun=Depends(butuh_akun),db=Depends(get_db)):
    from .operasional import baca
    return await baca(request,akun,db)
