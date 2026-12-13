import os,logging
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan import service,logic
from app.timbangan.antrean.presentation.controllers import DIST,respons
from app.timbangan.antrean.business.services import SesiBerubah
from ..business import use_cases
from .serializers import project

def siap():
    return os.getenv('TERAFLOW_REACT_JASA_TIMBANG','0')=='1'and(DIST/'index.html').is_file()
def shell(request):
    from app.timbangan.barang_masuk.presentation.controllers import shell as common
    from starlette.responses import HTMLResponse
    response=common(request,title='Jasa Timbang',marker='react-jasa-timbang-v1')
    source=response.body.decode().replace('id="root"','id="root" data-first-family="jasa-timbang"',1)
    return HTMLResponse(source,headers={k:v for k,v in response.headers.items() if k!='content-length'})
async def formulir(request,akun,db,kind=None):
    try:
        from app.timbangan.web import VERSI
        model,reader=await use_cases.baca(request,akun,db,kind,version=VERSI)
        response=respons(project(model));response.headers['X-TeraFlow-Form-Reader']=reader;return response
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except service.LayananError as exc:return respons({'code':'INVALID_COMMODITY','message':str(exc)},422)
    except SQLAlchemyError:
        logging.getLogger(__name__).exception('Jasa Timbang form read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Formulir Jasa Timbang belum dapat dibaca. Coba lagi.'},503)
async def periksa_isian(request,akun,raw,db):
    try:return respons(await use_cases.periksa_isian(request,akun,raw,db))
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)

    except service.LayananError as exc:return respons({'code':'INVALID_COMMODITY','message':str(exc)},422)
    except SQLAlchemyError:return respons({'code':'READ_UNAVAILABLE','message':'Aturan Jasa Timbang belum dapat dibaca.'},503)
