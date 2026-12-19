"""Exact #95 understands canonical Native receipt over its original queued wire."""
import os,sys,asyncio,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native95'))
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database
from app.timbangan import security,riwayat_rust as rr
from app.timbangan.web import pasang
from hmu_identitas.ruang_data import pasang_pagar
engine=create_async_engine(os.environ['DATABASE_URL']);database.SessionLocal=async_sessionmaker(engine,expire_on_commit=False);pasang_pagar(engine,wajib=True);app=FastAPI();pasang(app)
@app.get('/__fixture_build')
async def build():return {'commit':'27052330dec1de393cebe4e4e753744aa38e9ad2'}
async def main():
 try:
  await rr.mulai()
  if os.getenv('UJI_HTTP_FD'):
   import socket,uvicorn
   sock=socket.socket(fileno=int(os.environ['UJI_HTTP_FD']));sock.setblocking(False);server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));await server.serve(sockets=[sock]);return
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   if p.get('mode')=='legacy_plain':
    z=await c.post(p['path'],data=p['payload']);assert z.status_code==303 and 'ok='in z.headers.get('location',''),z.text
   else:
    z=await c.post(p['path'],data=p['payload'],headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'});assert z.status_code==200 and z.json()==p['answer'],z.text
  print('Exact95 source/sidecar queued replay of Native receipt PASS')
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
