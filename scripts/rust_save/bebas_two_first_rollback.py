"""Exact #86 synthetic receipt replay and same-tab cutover server."""
import os,sys,asyncio,json,socket,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native86'))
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
async def build():return {'commit':'890f862c2aecd50a4fd1638cc3ba274ba1deeac2'}
async def main():
 try:
  assert hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()=='c8e5719bf9ab27a38df00107f3dcca57d741d701b85acc6d128e252afd2a79ef'
  await rr.mulai()
  assert rr._PROSES and rr._PROSES.returncode is None and rr._KEMAMPUAN.get('partai_append_save_v1') is True and rr._KEMAMPUAN.get('partai_add_finish_save_v1') is True and rr._KEMAMPUAN.get('partai_create_save_v1') is True and rr._KEMAMPUAN.get('partai_create_regular_v2') is True and rr._KEMAMPUAN.get('partai_create_multi_v1') is True and rr._KEMAMPUAN.get('partai_create_finish_v1') is True and rr._KEMAMPUAN.get('partai_existing_batch_v1') is True and rr._KEMAMPUAN.get('first_regular_incoming_v1') is True and rr._KEMAMPUAN.get('first_regular_external_v1')is True and rr._KEMAMPUAN.get('first_transfer_manual_v1')is True and rr._KEMAMPUAN.get('first_incoming_jasa_v1')is True and rr._KEMAMPUAN.get('first_bebas_two_save_v1')is not True
  if os.getenv('UJI_HTTP_FD'):
   import uvicorn
   sock=socket.socket(fileno=int(os.environ['UJI_HTTP_FD']));sock.setblocking(False)
   server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));await server.serve(sockets=[sock]);return
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   r=await c.post(p['path'],data=p['payload'],headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'})
   assert r.status_code==200 and r.json()==p['answer'],r.text
   view=await c.get(f'/timbangan/tiket/{p["id"]}');assert view.status_code in (200,303)
   assert (await c.get(f'/timbangan/transaksi/{p["id"]}')).status_code==200
  print('Exact #86 BEBAS two-weigh first receipt replay PASS',flush=True)
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
