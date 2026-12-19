"""Exact #103 or compatible Native fixture; owned loopback only."""
import os,sys,asyncio,json,socket
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT/'tools/native103'
sys.path.insert(0,str(OLD if os.getenv('LEGACY_SOURCE','103')=='103'else ROOT))
import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database
from app.timbangan import security,riwayat_rust as rr
from app.timbangan.models import TimbanganKiriman
from app.timbangan.web import pasang
from hmu_identitas.ruang_data import pasang_pagar
engine=create_async_engine(os.environ['DATABASE_URL']);Session=async_sessionmaker(engine,expire_on_commit=False);database.SessionLocal=Session;pasang_pagar(engine,wajib=True);app=FastAPI();pasang(app)
@app.get('/__fixture_build')
async def build():return {'commit':'7860ea735e6601f916f779c88ef9ac9287bce729'if os.getenv('LEGACY_SOURCE','103')=='103'else'candidate104'}
async def main():
 try:
  if os.getenv('UJI_HTTP_FD'):
   import uvicorn
   sock=socket.socket(fileno=int(os.environ['UJI_HTTP_FD']));sock.setblocking(False);await uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3)).serve(sockets=[sock]);return
  p=json.loads(Path(os.environ['LEGACY_PAYLOAD']).read_text())
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1));body=p['payload'];id=p.get('id')
   z=await c.post(p['path'],data=body,headers=p.get('headers'));assert(z.status_code==303 and 'ok='in z.headers.get('location',''))or z.status_code==200,(z.status_code,z.text[:200])
   id=int((z.json()['tujuan']if z.status_code==200 else z.headers['location']).split('?')[0].rsplit('/',1)[1])
   async with Session()as db:r=await db.get(TimbanganKiriman,body['kunci']);answer=json.loads(r.jawaban)if r is not None and r.jawaban else None
   print('RESULT='+json.dumps(dict(id=id,receipt=answer,source=(await build())['commit'])))
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
