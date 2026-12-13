"""HTML/JSON adapters only; canonical session and readers remain in place."""
import html
import os
from urllib.parse import urlencode
from starlette.responses import HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan.antrean.presentation.controllers import DIST,canonical_assets,respons
from app.timbangan.antrean.business.services import SesiBerubah
from ..business import use_cases

def siap():
    return os.getenv('TERAFLOW_REACT_BERANDA','0')=='1' and (DIST/'index.html').is_file()

def shell(request):
    source=(DIST/'index.html').read_text().replace('Partai kecil · TeraFlow','Beranda · TeraFlow')
    source=source.replace('<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>','<h1>Beranda</h1><p>Memuat Beranda…</p>')
    params=dict(request.query_params);params['mode']='native'
    fallback='/timbangan/?'+urlencode(params)
    source=source.replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>','<a href="'+html.escape(fallback,quote=True)+'">Buka Beranda lama</a>')
    return HTMLResponse(canonical_assets(source,request),headers={'Cache-Control':'private, no-store','X-TeraFlow-Frontend':'react-beranda-v1'})

async def baca(request,akun,db):
    try:
        data,reader=await use_cases.baca(request,akun,db)
        response=respons(data);response.headers['X-TeraFlow-Beranda-Reader']=reader
        return response
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except SQLAlchemyError:
        import logging
        logging.getLogger(__name__).exception('Beranda read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Beranda belum dapat dibaca. Coba lagi.'},503)
