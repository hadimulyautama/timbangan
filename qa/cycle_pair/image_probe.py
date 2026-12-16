"""Run by the unmodified built image ENTRYPOINT, synthetic ASGI route probe.
No background provider workers or arbitrary production URLs are started.
"""
import asyncio,json,os,sys
from uuid import uuid4
from sqlalchemy import text
from sqlalchemy.engine import make_url
import httpx
u=make_url(os.environ['DATABASE_URL']);assert u.host=='127.0.0.1'and u.database.startswith('uji_tf_pair_')
a=json.loads(os.environ['PAIR_IMAGE_ARGS']);kind=os.environ['PAIR_IMAGE_APP']
async def main():
 from app import database
 async with database.SessionLocal()as db:
  assert(await db.execute(text('SHOW TimeZone'))).scalar_one()==os.environ['APP_TIMEZONE']
  expected={'alembic_version':'0136_siklus_timbang','alembic_version_timbangan':'0052_siklus_pengiriman'}
  for table,head in expected.items():assert(await db.execute(text('SELECT version_num FROM '+table))).scalar_one()==head
 if kind=='padiflow':
  from app.main import app
  from app.models import ProduksiAkun
  from app.web import security,csrf
  async with database.SessionLocal()as db:actor=await db.get(ProduksiAkun,a['operator_account'])
  assert actor and actor.status=='aktif'
  cookies={security.NAMA_COOKIE:security.buat_token(actor),csrf.NAMA_COOKIE:csrf.terbitkan_baru()}
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',cookies=cookies,follow_redirects=True)as c:
   # CSRF from the actual signed synthetic cookie; no auth bypass.
   from app.web import csrf
   body=dict(kunci=str(uuid4()),perintah_id=a['rid'],baru=True,siklus_sebelumnya=a['cid'])
   response=await c.post('/api/actions/siklus-timbang/mulai',json=body,headers={csrf.NAMA_HEADER:csrf.untuk_sesi(c.cookies.get(csrf.NAMA_COOKIE),security.baca_token(c.cookies.get(security.NAMA_COOKIE)))})
   # Header must carry the same CSRF value used by the app's own cookie API.
   assert response.status_code==409,(response.status_code,response.text)
   existing=await c.get('/api/actions/siklus-timbang/'+a['cid']);assert existing.status_code==200
   assert existing.json()['tiket_id']==a['tid']
 else:
  from app.timbangan.main import app
  from app.timbangan.security import buat_token_bersama,NAMA_COOKIE
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',cookies={NAMA_COOKIE:buat_token_bersama(a['account'],versi=1)},follow_redirects=True)as c:
   read=await c.get('/timbangan/transaksi/'+str(a['tid']));assert read.status_code==200 and 'Verifikasi PadiFlow tertunda' in read.text
   new=await c.get('/timbangan/timbang/PENGIRIMAN',params={'siklus_pengiriman_id':str(uuid4())});assert new.status_code==200 and 'name="segel_siklus"'not in new.text
   retry=await c.post('/timbangan/transaksi/'+str(a['tid'])+'/koreksi/sinkronisasi',data=dict(cycle_key=a['key']));assert retry.status_code==200 and 'PadiFlow mengonfirmasi acuan yang tersimpan' in retry.text
   health=await c.get('/health');assert health.status_code==200 and health.json()['skema']['selaras']
 async with database.SessionLocal()as db:
  for table,head in expected.items():assert(await db.execute(text('SELECT version_num FROM '+table))).scalar_one()==head
 print('IMAGE_PROBE_PASS',json.dumps(dict(app=kind,flag_off=True,head_retained=expected,existing_ticket=a['tid'],runtime=sys.version.split()[0],asgi_route_probe=True,default_background_workers_started=False)),flush=True)
asyncio.run(main())
