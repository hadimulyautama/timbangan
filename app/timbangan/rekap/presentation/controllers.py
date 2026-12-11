import logging,os,html
from urllib.parse import urlencode
from fastapi import Request
from starlette.responses import HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan.antrean.presentation.controllers import DIST,scope,respons,canonical_assets
from app.timbangan.antrean.business.use_cases import konteks as context_data
from app.timbangan.rekap.business import use_cases
from app.timbangan.rekap.business.services import Periode,FilterTidakSah,SesiBerubah,periksa

def siap():
    if os.environ.get('TERAFLOW_REACT_REKAP','1')!='1':return False
    try:return '<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>' in (DIST/'index.html').read_text()
    except OSError:return False
def shell(request):
    source=(DIST/'index.html').read_text()
    q={k:v for k,v in request.query_params.items() if k in ('dari','sampai','halaman','batas')}
    q.update(tab='rekap',mode='native')
    native=html.escape('/timbangan/laporan?'+urlencode(q),quote=True)
    source=source.replace('Partai kecil · TeraFlow','Rekap · TeraFlow').replace('<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>','<h1>Laporan &amp; Pemeriksaan</h1><p>Memuat Rekap…</p>').replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>',f'<a href="{native}">Buka laporan lama</a>')
    return HTMLResponse(canonical_assets(source,request),headers={'Cache-Control':'no-store','X-TeraFlow-Frontend':'react-rekap-v1'})
async def konteks(request,actor,today,zona,versi):
    periksa(actor);f=Periode.parse('','',1,20,today)
    return respons({**context_data(actor,scope=scope(request,actor),zona=zona,versi=versi),'defaults':{'dari':f.dari.isoformat(),'sampai':f.sampai.isoformat()}})
async def baca(request:Request,actor,repo,dari,sampai,halaman,batas,today,*,daftar=False):
    try:
        f=Periode.parse(dari,sampai,halaman,batas,today)
        data,reader=await use_cases.baca(repo,actor,f,scope=scope(request,actor),expected=request.headers.get('x-teraflow-scope'),daftar=daftar)
        result=respons(data);result.headers['X-TeraFlow-Rekap-Reader']=reader;return result
    except FilterTidakSah as exc:return respons({'code':'INVALID_FILTER','message':str(exc)},422)
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except PermissionError:return respons({'code':'ACCESS_DENIED','message':'Laporan hanya tersedia untuk Admin.'},403)
    except (SQLAlchemyError,ValueError,ArithmeticError):
        logging.getLogger(__name__).exception('Rekap read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Laporan belum dapat dibaca. Coba lagi.'},503)
