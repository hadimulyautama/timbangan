from __future__ import annotations
import hashlib, hmac, json, os
from pathlib import Path
import logging
from sqlalchemy.exc import SQLAlchemyError
from fastapi import Request
from starlette.responses import FileResponse, JSONResponse
from app.config import settings
from app.timbangan.security import NAMA_COOKIE, _kunci
from app.timbangan.antrean.business import use_cases
from app.timbangan.antrean.business.services import Filter, FilterTidakSah, SesiBerubah

DIST=Path(__file__).resolve().parents[4]/'frontend'/'antrean'/'dist'
def siap():return os.environ.get('TERAFLOW_REACT_ANTREAN','1')=='1' and (DIST/'index.html').is_file()
def shell():return FileResponse(DIST/'index.html',headers={'Cache-Control':'no-store','X-TeraFlow-Frontend':'react-antrean-v1'})
def scope(request,actor):
    from hmu_identitas.ruang_data import klaim_sesi
    payload=json.dumps([actor.id,actor.role,request.cookies.get(NAMA_COOKIE,''),klaim_sesi()],sort_keys=True,separators=(',',':'))
    return hmac.new(_kunci(),payload.encode(),hashlib.sha256).hexdigest()
def respons(data,status=200,reader=None):
    headers={'Cache-Control':'no-store','Vary':'Cookie, X-TeraFlow-Scope'}
    if reader:headers['X-TeraFlow-Antrean-Reader']=reader
    return JSONResponse(data,status_code=status,headers=headers)
async def daftar(request:Request,actor,halaman:int,batas:int,q:str,repo):
    try:
        try: halaman,batas=int(halaman),int(batas)
        except (ValueError,TypeError):raise FilterTidakSah("Ukuran atau halaman tidak sah.")
        data,reader=await use_cases.daftar(repo,actor,Filter(halaman,batas,q.strip()),scope=scope(request,actor),expected_scope=request.headers.get('x-teraflow-scope'))
        return respons(data,reader=reader)
    except FilterTidakSah as exc:return respons({'code':'INVALID_FILTER','message':str(exc)},422)
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except SQLAlchemyError:
        logging.getLogger(__name__).exception('Antrean read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Daftar belum dapat dibaca. Coba lagi.'},503)
async def konteks(request,actor):
    nav=[{'href':'/timbangan/','label':'Beranda'},{'href':'/timbangan/tiket','label':'Tiket Aktif'}, {'href':'/timbangan/transaksi','label':'Riwayat'}]
    if actor.is_admin:nav.append({'href':'/timbangan/laporan','label':'Laporan'})
    nav.append({'href':'/timbangan/pengaturan','label':'Pengaturan'})
    from app.timbangan.web import VERSI
    return respons(use_cases.konteks(actor,scope=scope(request,actor),nav=nav,zona=settings.app_timezone,versi=VERSI))
