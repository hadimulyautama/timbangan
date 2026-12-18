"""Exact #67 source replays a new queued draft, and finishes via the new sidecar."""
import os,sys,asyncio,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native67'))
import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database
from app.timbangan import security,riwayat_rust as rr
from app.timbangan.web import pasang
from hmu_identitas.ruang_data import pasang_pagar
engine=create_async_engine(os.environ['DATABASE_URL']);database.SessionLocal=async_sessionmaker(engine,expire_on_commit=False);pasang_pagar(engine,wajib=True)
app=FastAPI();pasang(app)
async def main():
 try:
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  await rr.mulai();assert rr._KEMAMPUAN.get('second_regular_draft_v1')is True
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture')as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   async def send(d):return await c.post(f'/timbangan/tiket/{d["id"]}',data=d['payload'],headers={'x-timbangan-kiriman':d['payload']['kunci'],'x-timbangan-akun':'101'})
   r=await send(p['replay']);assert r.status_code==200 and r.json()==p['replay']['answer'],r.text
   assert (await c.get(f'/timbangan/tiket/{p["replay"]["id"]}')).status_code==200
   r=await send(p['finish']);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')=='laravel-rust',r.text
  print('Exact #67 rollback replay and legacy finish plan PASS',flush=True)
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
