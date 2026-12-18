"""Read/replay new Rust receipt through exact #66, on the same owned fixture."""
import os,sys,asyncio,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native66'))
import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from sqlalchemy import text
from app import database
from app.timbangan import security
from app.timbangan.web import pasang
from hmu_identitas.ruang_data import pasang_pagar
engine=create_async_engine(os.environ['DATABASE_URL']);database.SessionLocal=async_sessionmaker(engine,expire_on_commit=False);pasang_pagar(engine,wajib=True)
app=FastAPI();pasang(app)
async def main():
 try:
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  assert not (ROOT/'tools/native66/app/timbangan/timbang_kedua/write').exists()
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture')as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   r=await c.post(f'/timbangan/tiket/{p["id"]}',data=p['payload'],headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'})
   assert r.status_code==200 and r.json()==p['answer'],r.text
   assert (await c.get(f'/timbangan/transaksi/{p["id"]}')).status_code==200
  print('Exact #66 rollback read/replay PASS',flush=True)
 finally:await engine.dispose()
asyncio.run(main())
