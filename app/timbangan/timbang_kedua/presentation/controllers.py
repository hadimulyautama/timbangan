import os,logging
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan import service
from app.timbangan.antrean.presentation.controllers import DIST,respons
from app.timbangan.antrean.business.services import SesiBerubah
from ..business import use_cases

def siap():return os.getenv('TERAFLOW_REACT_TIMBANG_KEDUA','0')=='1' and (DIST/'index.html').is_file()
def shell(request):
    from app.timbangan.barang_masuk.presentation.controllers import shell as common
    response=common(request,title='Timbang kedua',marker='react-timbang-kedua-v1')
    from app.timbangan.web import VERSI
    body=response.body.decode().replace('</head>',f'<link rel="stylesheet" href="/timbangan/static/timbang-kedua-desain.css?v={VERSI}"></head>')
    from starlette.responses import HTMLResponse
    return HTMLResponse(body,headers={k:v for k,v in response.headers.items() if k!='content-length'})

async def form(request,akun,db,ident):
    if not siap():return respons({'code':'UNSUPPORTED','message':'Buka tampilan lama.'},404)
    try:
        from app.timbangan.web import VERSI
        data,reader=await use_cases.form(request,akun,db,ident,VERSI)
        response=respons(data);response.headers['X-TeraFlow-Form-Reader']=reader;return response
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except service.LayananError as exc:return respons({'code':'UNAVAILABLE','message':str(exc)},422)
    except SQLAlchemyError:
        logging.getLogger(__name__).exception('Second weighing form unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Formulir belum dapat dibaca. Coba lagi.'},503)
