"""Session/transport adapter; profile reading is owned by the Rust use case.
No selected-account input, credentials or business write is accepted here.
"""
import base64,hashlib,hmac,json,os,time
from datetime import datetime,timezone
import httpx
from fastapi import Request
from app.config import settings
from app.timbangan import riwayat_rust as rr,versi,format as fmt
from app.timbangan.security import butuh_akun
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.antrean.presentation.controllers import scope,respons
from app.timbangan.antrean.business.use_cases import konteks
PATH='/timbangan/api/v1/pengaturan/akun'
FIELDS={'akun','nama','username','role','peran','tertaut','profil_bisa_diubah','perangkat_kode','terakhir_login'}
def native(a):
 stamp=a.terakhir_login
 if stamp is not None:
  if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=timezone.utc)
  stamp=stamp.astimezone(timezone.utc).isoformat()
 return dict(akun=str(a.id),nama=a.nama,username=a.username,role=a.role,peran=a.role_label,tertaut=a.tertaut,profil_bisa_diubah=not a.tertaut,perangkat_kode=a.perangkat_kode,terakhir_login=stamp)
def codec(data,a):
 if not isinstance(data,dict)or set(data)!=FIELDS:raise ValueError('Profile contract changed')
 if data['akun']!=str(a.id)or data['role']!=a.role or data['peran']!=a.role_label:raise ValueError('Profile identity changed')
 if not all(isinstance(data[k],str)for k in('akun','nama','username','role','peran')):raise ValueError('Invalid profile')
 if type(data['tertaut'])is not bool or type(data['profil_bisa_diubah'])is not bool or data['profil_bisa_diubah']is not(not data['tertaut']):raise ValueError('Invalid ownership hint')
 if data['perangkat_kode']is not None and not isinstance(data['perangkat_kode'],str):raise ValueError('Invalid device')
 if data['terakhir_login']is not None:
  value=datetime.fromisoformat(data['terakhir_login'])
  if value.tzinfo is None:raise ValueError('Missing timestamp zone')
  data['terakhir_login']=value.astimezone(timezone.utc).isoformat()
 return data
async def rust(a):
 if(os.getenv('TERAFLOW_RUST_PENGATURAN_AKUN','1')!='1'or not rr._aktif()or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None):return None
 from hmu_identitas.ruang_data import klaim_sesi
 claims=klaim_sesi()
 if not claims:return None
 proof={**claims,'actor':a.id,'role':a.role,'exp':int(time.time())+2,'path':PATH,'contract':1,'params':{}}
 encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
 signature=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
 try:
  response=await rr._KLIEN.get('/api/v1/pengaturan/akun',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':signature})
  if response.status_code!=200 or len(response.content)>16384:return None
  return codec(response.json(),a)
 except(httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError):return None
async def baca(request:Request,akun):
 if request.query_params:return respons({'code':'INVALID_QUERY','message':'Akun dipilih dari sesi, bukan parameter.'},422)
 expected=scope(request,actor(akun));given=request.headers.get('x-teraflow-scope')
 if given and given!=expected:return respons({'code':'SESSION_CHANGED','message':'Sesi berubah. Muat ulang akun.'},409)
 data=await rust(akun)
 # Reuse canonical session/product checks after success OR reader failure.
 # Revocation/expiry must win over a stale successful/fallback profile.
 current=await butuh_akun(request)
 if scope(request,actor(current))!=expected:return respons({'code':'SESSION_CHANGED','message':'Sesi berubah. Muat ulang akun.'},409)
 fallback=native(current);reader='laravel-rust'if data is not None else'native'
 if data is not None and any(data[k]!=fallback[k]for k in('nama','username','tertaut','perangkat_kode')):
  return respons({'code':'SESSION_CHANGED','message':'Profil berubah. Muat ulang akun.'},409)
 data=data if data is not None else fallback
 date=datetime.fromisoformat(data['terakhir_login'])if data['terakhir_login']else None
 version=await versi.info()
 response=respons({**konteks(actor(current),scope=expected,zona=settings.app_timezone,versi=version['versi']),
  'perangkat':current.perangkat_kode or '—','profil':{**data,'terakhir_login_tampil':fmt.tgl_jam(date)},
  'skema':{k:version[k]for k in('keadaan','revisi','head')}if current.is_admin else None})
 response.headers['X-TeraFlow-Reader']=reader
 return response
