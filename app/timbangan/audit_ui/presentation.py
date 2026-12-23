"""GET biasa dengan penjaga Super Admin existing; bukan endpoint antar-aplikasi."""
import html,os
from urllib.parse import urlencode
from fastapi import APIRouter,Depends,Request
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import HTMLResponse
from app.config import settings
from app.timbangan import web
from app.timbangan.db import get_db
from app.timbangan.security import butuh_super,butuh_akun
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.antrean.presentation.controllers import DIST,canonical_assets,scope,respons
from app.timbangan.antrean.business.use_cases import konteks
from .reader import bahan
from .projection import proyeksi

router=APIRouter(prefix="/timbangan/api/v1",tags=["Jejak audit v1"])

def siap():
    # Mengikuti migrasi Pengaturan existing, dengan sakelar rollback sendiri.
    return os.getenv("TERAFLOW_REACT_AUDIT",os.getenv("TERAFLOW_REACT_PENGATURAN","0"))=="1" and (DIST/"index.html").is_file()

def shell(request,akun):
    source=(DIST/"index.html").read_text().replace("Partai kecil · TeraFlow","Jejak audit · TeraFlow")
    source=source.replace('id="root"','id="root" data-audit-scope="'+html.escape(scope(request,actor(akun)),quote=True)+'"',1)
    source=source.replace("<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>","<h1>Jejak audit</h1><p>Memuat jejak audit…</p>")
    fallback="/timbangan/audit?"+urlencode({**dict(request.query_params),"mode":"native"})
    source=source.replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>','<a href="'+html.escape(fallback,quote=True)+'">Buka jejak audit lama</a>')
    return HTMLResponse(canonical_assets(source,request),headers={"Cache-Control":"private, no-store","X-TeraFlow-Frontend":"react-audit-v1"})

@router.get("/audit")
async def baca(request:Request,akun=Depends(butuh_super),db=Depends(get_db)):
    if any(k not in {"dari","sampai","aksi","oleh","cari","hal","per_halaman","posisi"} for k in request.query_params):
        return respons({"code":"INVALID_QUERY","message":"Saringan jejak audit tidak sah."},422)
    expected=scope(request,actor(akun));identity=(akun.id,akun.role)
    supplied=request.headers.get("x-teraflow-scope")
    if supplied and supplied!=expected:
        return respons({"code":"SESSION_CHANGED","message":"Sesi berubah. Muat ulang jejak audit."},409)
    try:
        data=proyeksi(await bahan(db,request.query_params))
        current=await butuh_akun(request)
        await butuh_super(current)
    except SQLAlchemyError:
        return respons({"code":"READ_UNAVAILABLE","message":"Jejak audit belum dapat dibaca. Coba lagi."},503)
    except ValueError:
        return respons({"code":"INVALID_QUERY","message":"Saringan jejak audit tidak sah."},422)
    if (current.id,current.role)!=identity or scope(request,actor(current))!=expected:
        return respons({"code":"SESSION_CHANGED","message":"Sesi berubah. Muat ulang jejak audit."},409)
    return respons({**konteks(actor(current),scope=expected,zona=settings.app_timezone,versi=web.VERSI),**data})
