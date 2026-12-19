"""Exact #98 Native floor on owned loopback fixtures only."""
import os,sys,asyncio,json,socket,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native98'))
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
async def build():return {'commit':'8c8b72e0fb473ef2c8a1aa2a3bc1071e5efd5709'}
async def main():
 try:
  assert hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()=='5b269d7c8a47159e092b19082a623c21c280fa6d5393694b0c827ecb4382a743'
  await rr.mulai();assert not rr._KEMAMPUAN.get('first_regular_plain_external_v1')
  if os.getenv('UJI_HTTP_FD'):
   import uvicorn
   sock=socket.socket(fileno=int(os.environ['UJI_HTTP_FD']));sock.setblocking(False);server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));await server.serve(sockets=[sock]);return
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'}if p.get('queued')else{}
   z=await c.post(p['path'],data=p['payload'],headers=headers)
   if p.get('new_intent'):assert z.status_code==303 and 'ok='in z.headers.get('location',''),z.text
   elif headers:assert z.status_code==200 and z.json()==p['answer'],z.text
   else:
    from urllib.parse import parse_qs
    a,b=urlsplit(z.headers.get('location','')),urlsplit(p['answer']['tujuan']);assert z.status_code==303 and (a.scheme,a.netloc,a.path,parse_qs(a.query))==(b.scheme,b.netloc,b.path,parse_qs(b.query)),(z.status_code,z.text)
   if p.get('output'):Path(p['output']).write_text(json.dumps({'status':z.status_code,'location':z.headers.get('location')}))
  print('Exact98 Native floor PASS')
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
