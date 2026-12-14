import os,logging
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan import service
from app.timbangan.antrean.presentation.controllers import DIST,respons
from app.timbangan.antrean.business.services import SesiBerubah
from ..business import use_cases
from .serializers import project

def siap():return os.getenv('TERAFLOW_REACT_PARTAI_FORM','0')=='1' and (DIST/'index.html').is_file()
def shell(request):
    from app.timbangan.barang_masuk.presentation.controllers import shell as common
    return common(request,title='Timbang partai kecil',marker='react-partai-form-v1')
async def formulir(request,akun,db,kind=None,ident=None):
    try:
        from app.timbangan.web import VERSI
        data,reader=await use_cases.baca(request,akun,db,kind,ident,VERSI)
        response=respons(project(data));response.headers['X-TeraFlow-Form-Reader']=reader;return response
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except service.LayananError as exc:return respons({'code':'INVALID_PARTAI','message':str(exc)},422)
    except SQLAlchemyError:
        logging.getLogger(__name__).exception('Partai form read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Formulir partai belum dapat dibaca. Coba lagi.'},503)
