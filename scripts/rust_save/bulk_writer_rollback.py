"""Run exact source107 receipt replay, not a rewritten compatibility mock."""
import os,sys,json,asyncio
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/native107/scripts/rust_save'));sys.path.insert(0,str(ROOT/'tools/native107'))
import entry as B
import httpx
from sqlalchemy import text
async def main():
 d=json.loads(Path(os.environ['BULK_ROLLBACK']).read_text());id=d['ticket']
 # Exact old runtime imported from archived source, new curah module absent.
 import app.timbangan.service as service
 assert Path(service.__file__).is_relative_to(ROOT/'tools/native107')
 async with B.engine.connect()as db:
  versions=list(await db.scalars(text('SELECT version_num FROM alembic_version_timbangan')));assert versions==['0052_siklus_pengiriman']
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  for _ in range(2):
   z=await B.post(c,id,d['payload']);assert z.status_code==200 and z.json()==d['answer'],z.text
  z=await c.post(f'/timbangan/tiket/{id}',data=d['payload']);assert z.status_code==303,z.text
 if os.getenv('BULK_PF_ORIGIN'):
  from dataclasses import replace
  from app.timbangan import klien_produksi as KP
  KP.settings=replace(KP.settings,produksi_api_url=os.environ['BULK_PF_ORIGIN'],produksi_api_token='synthetic-only',produksi_web_url=os.environ['BULK_PF_ORIGIN'])
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));z=await admin.get(f'/timbangan/transaksi/{id}?mode=native');assert z.status_code==200 and 'Diterima otomatis'in z.text and '20,00 kg'in z.text and 'Curah'in z.text,z.text[-1200:]
 print('PASS exact107 queue receipt and completed Native replay; schema retained')
 await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
