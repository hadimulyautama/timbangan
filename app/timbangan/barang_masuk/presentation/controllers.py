import os,html,logging
from urllib.parse import urlencode
from starlette.responses import HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan import service
from app.timbangan.antrean.presentation.controllers import DIST,canonical_assets,respons
from app.timbangan.antrean.business.services import SesiBerubah
from ..business import use_cases

def siap():
    return os.getenv('TERAFLOW_REACT_BARANG_MASUK_UI','0') == '1' and (DIST/'index.html').is_file()

def shell(request,*,title='Barang Masuk',marker='react-barang-masuk-v1'):
    source=(DIST/'index.html').read_text()
    source=source.replace('Partai kecil · TeraFlow',html.escape(title)+' · TeraFlow')
    source=source.replace('<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>','<h1>'+html.escape(title)+'</h1><p>Menyiapkan halaman…</p>')
    params=dict(request.query_params);params['mode']='native'
    fallback=request.url.path+'?'+urlencode(params)
    source=source.replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>','<a href="'+html.escape(fallback,quote=True)+'">Buka tampilan lama</a>')
    from app.timbangan.web import VERSI
    css=''.join('<link rel="stylesheet" href="/timbangan/static/'+name+'.css?v='+str(VERSI)+'">' for name in ('formulir','panduan','timbang-pertama-desain'))
    source=canonical_assets(source,request).replace('</head>',css+'</head>')
    return HTMLResponse(source,headers={'Cache-Control':'private, no-store','X-TeraFlow-Frontend':marker})

async def baca(request,akun,db,kind=None):
    try:
        from app.timbangan.web import VERSI
        from .serializers import project
        model,reader=await use_cases.baca(request,akun,db,kind,version=VERSI)
        data=project(model)
        response=respons(data);response.headers['X-TeraFlow-Form-Reader']=reader
        return response
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except service.LayananError as exc:return respons({'code':'INVALID_COMMODITY','message':str(exc)},422)
    except SQLAlchemyError:
        logging.getLogger(__name__).exception('Barang Masuk form read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Formulir belum dapat dibaca. Coba lagi.'},503)

async def detail(request,akun,db,ident):
    if not siap():return respons({'code':'INBOUND_DETAIL_UNSUPPORTED','message':'Buka rincian lama.'},404)
    try:return respons(await use_cases.detail(request,akun,db,ident))
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except service.LayananError as exc:return respons({'code':'NOT_FOUND','message':str(exc)},404)
    except SQLAlchemyError:return respons({'code':'READ_UNAVAILABLE','message':'Rincian belum dapat dibaca. Coba lagi.'},503)

async def periksa_isian(request,akun,raw):
    try:return respons(await use_cases.periksa_isian(request,akun,raw))
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
