"""Exact #68 reads/replays the new Jasa receipt on the same owned fixture."""
import os,sys,asyncio,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/native68'))
import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database
from app.timbangan import security
from app.timbangan.web import pasang
from hmu_identitas.ruang_data import pasang_pagar
engine=create_async_engine(os.environ['DATABASE_URL']);database.SessionLocal=async_sessionmaker(engine,expire_on_commit=False);pasang_pagar(engine,wajib=True)
app=FastAPI();pasang(app)
async def main():
 try:
  p=json.loads(Path(os.environ['ROLLBACK_PAYLOAD']).read_text())
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   if p.get('probe_plain'):
    from sqlalchemy import text
    for _ in range(2):assert (await c.post(f'/timbangan/tiket/{p["id"]}',data=p['payload'])).status_code==303
    async with engine.connect()as db:
     audits=await db.scalar(text("SELECT count(*) FROM timbangan_audit WHERE entitas='transaksi' AND entitas_id=(SELECT kode FROM timbangan_transaksi WHERE id=:id) AND aksi='SIMPAN_SEMENTARA'"),{'id':p['id']})
     receipts=await db.scalar(text('SELECT count(*) FROM timbangan_kiriman WHERE kunci=:key'),{'key':p['payload']['kunci']})
    assert audits==2 and receipts==0,(audits,receipts)
    print('Exact #68 plain retry: two audits, no receipt; unsafe to migrate with rollback unchanged',flush=True);return
   r=await c.post(f'/timbangan/tiket/{p["id"]}',data=p['payload'],headers={'x-timbangan-kiriman':p['payload']['kunci'],'x-timbangan-akun':'101'})
   assert r.status_code==200 and r.json()==p['answer'],r.text
   assert (await c.get(f'/timbangan/tiket/{p["id"]}')).status_code==200
  print('Exact #68 queued Jasa receipt replay PASS',flush=True)
 finally:await engine.dispose()
asyncio.run(main())
