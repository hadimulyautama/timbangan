"""Exact #92 source/binary replay and old-tab fixture server; synthetic DB only."""
import os,sys,asyncio,json,socket,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native92'))
from urllib.parse import urlsplit
u=urlsplit(os.environ["DATABASE_URL"]);assert u.hostname=="127.0.0.1"and u.path.startswith("/uji_save_")
import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database
from app.timbangan import security,riwayat_rust as rr
from app.timbangan.web import pasang
from hmu_identitas.ruang_data import pasang_pagar
engine=create_async_engine(os.environ['DATABASE_URL']);database.SessionLocal=async_sessionmaker(engine,expire_on_commit=False);pasang_pagar(engine,wajib=True);app=FastAPI();pasang(app)
@app.get('/__fixture_build')
async def build():return {'commit':'b8ba12b459f0626aa35d48e0903c62cd314bb0b8'}
async def main():
 try:
  assert hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()=='b439581270bffbd1a0f810702038caf28be8de6fc9918a0bafdb873b9c7df0c3'
  await rr.mulai();assert rr._PROSES.returncode is None and rr._KEMAMPUAN.get('first_bebas_two_save_v1')is True and rr._KEMAMPUAN.get('first_transfer_identity_v1')is not True
  if os.getenv('UJI_HTTP_FD'):
   import uvicorn
   sock=socket.socket(fileno=int(os.environ['UJI_HTTP_FD']));sock.setblocking(False);server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));await server.serve(sockets=[sock]);return
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  if p.get('expected_status'):
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
    c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1));z=await c.post(p['path'],data=p['payload'],headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'});assert z.status_code==p['expected_status']and z.json()==p['expected_json'],z.text
   print('Exact92 unusual parser response preserved PASS',flush=True);return

  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1));z=await c.post(p['path'],data=p['payload'],headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'});assert z.status_code==200 and z.json()==p['answer'],z.text;assert(await c.get(f'/timbangan/transaksi/{p["id"]}')).status_code==200
  print('Exact92 replay/read PASS',flush=True)
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
