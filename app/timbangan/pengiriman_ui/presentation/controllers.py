import os,logging
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan import service
from app.timbangan.antrean.presentation.controllers import DIST,respons
from app.timbangan.antrean.business.services import SesiBerubah
from ..business import use_cases
from .serializers import project

def siap():return os.getenv('TERAFLOW_REACT_PENGIRIMAN_UI','0')=='1'and(DIST/'index.html').is_file()
def shell(request):
    from app.timbangan.barang_masuk.presentation.controllers import shell as common
    return common(request,title='Pengiriman',marker='react-pengiriman-ui-v1')
async def formulir(request,akun,db):
    try:
        from app.timbangan.web import VERSI
        model,reader=await use_cases.baca(request,akun,db,version=VERSI)
        response=respons(project(model));response.headers['X-TeraFlow-Form-Reader']=reader;return response
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except service.LayananError as exc:return respons({'code':'INVALID_COMMODITY','message':str(exc)},422)
    except SQLAlchemyError:
        logging.getLogger(__name__).exception('Pengiriman form read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Formulir pengiriman belum dapat dibaca. Coba lagi.'},503)
async def periksa(request,akun,raw):
    try:return respons(await use_cases.periksa(request,akun,raw))
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
