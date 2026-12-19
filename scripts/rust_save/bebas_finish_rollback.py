"""Exact #71 receipt replay, or the old fixture HTTP server for same-tab cutover."""
import os,sys,asyncio,json,socket
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native71'))
import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database
from app.timbangan import security,riwayat_rust as rr
from app.timbangan.web import pasang
from hmu_identitas.ruang_data import pasang_pagar
engine=create_async_engine(os.environ['DATABASE_URL']);database.SessionLocal=async_sessionmaker(engine,expire_on_commit=False);pasang_pagar(engine,wajib=True)
app=FastAPI();pasang(app)
@app.get('/__fixture_build')
async def build():return {'commit':'8b2bc533d0ec87e0d81994b814c437428e56f784'}
async def main():
 try:
  await rr.mulai()
  if os.getenv('UJI_HTTP_FD'):
   import uvicorn
   sock=socket.socket(fileno=int(os.environ['UJI_HTTP_FD']));sock.setblocking(False)
   server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));await server.serve(sockets=[sock]);return
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   r=await c.post(f'/timbangan/tiket/{p["id"]}',data=p['payload'],headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'})
   assert r.status_code==200 and r.json()==p['answer'],r.text
   view=await c.get(f'/timbangan/tiket/{p["id"]}');assert view.status_code==303 and f'/transaksi/{p["id"]}'in view.headers['location']
   assert (await c.get(f'/timbangan/transaksi/{p["id"]}')).status_code==200
  print('Exact #71 queued BEBAS finish receipt replay PASS',flush=True)
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
