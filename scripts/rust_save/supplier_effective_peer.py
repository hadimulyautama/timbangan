"""Exact live-tree PF read-only fixture server and partial-return audit. Loopback only."""
import os,sys,json,asyncio,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/padiflow-live'))
assert subprocess.check_output(['git','-C',str(ROOT/'tools/padiflow-live'),'rev-parse','HEAD^{tree}'],text=True).strip()=='e296a4e5461930716a5487abc35b828647ddd7a0'
from fastapi import FastAPI
from sqlalchemy import text,select
from app import database
from hmu_identitas.ruang_data import pasang_pagar
pasang_pagar(database.engine,wajib=True)if database.engine is not None else None
from app.web import internal
app=FastAPI();app.include_router(internal.router)
@app.get('/_fixture_ready')
async def ready():return dict(tree='e296a4e5461930716a5487abc35b828647ddd7a0')
async def partial():
 from app.models import User,OutgoingRecord,OutgoingItem,ByproductStock,CustomerReturn
 from app.services import retur_pengajuan as R,retur_penerimaan as W,retur_detail_timbang as D
 data=json.loads(Path(os.environ['PARTIAL_FIXTURE']).read_text());tid=data['ticket']
 async with database.SessionLocal()as db:
  item=await db.get(OutgoingItem,910);item.item_type='byproduct_curah';item.berat_kg=50;item.berat_perintah_kg=50;item.jenis_byproduct='bekatul';item.jumlah_karung=None
  rec=await db.get(OutgoingRecord,910);rec.status='selesai';rec.timbangan_transaksi_id=None
  await db.flush();proposal=await R.simpan(db,pengiriman_id=910,tiket_id=tid,jumlah={910:'20'},pelaku_id=2);rid=proposal.id;await db.commit()
 async with database.SessionLocal()as db:
  # Stock acceptance uses its unchanged native service on synthetic rows only.
  accepted=await W.periksa_dan_terima(db,rid);await db.commit();assert accepted is not None
 async with database.SessionLocal()as db:
  before=int(await db.scalar(text('SELECT count(*)FROM customer_returns')));again=await W.periksa_dan_terima(db,rid);await db.commit();assert again.id==accepted.id
 async with database.SessionLocal()as db:
  await db.execute(text('SET TRANSACTION READ ONLY'));view=await D.baca(db,tid);original=await db.get(OutgoingItem,910);assert original.berat_kg==50 and int(await db.scalar(text('SELECT count(*)FROM customer_returns')))==before
  assert view['status']=='diterima_otomatis'and str(view['penerimaan']['berat_stok_kg'])in('20','20.00','20.000');await db.rollback()
 print('RESULT='+json.dumps(dict(partial_original_kg=50,returned_kg=20,not_returned_kg=30,original_outgoing_invariant=True,one_receipt=True,detail_status=view['status'],production=False)))
async def transfer_control():
 from types import SimpleNamespace
 from decimal import Decimal
 from sqlalchemy import func
 from app.models import User,Warehouse,PermintaanPk,InternalTransfer
 from hmu_core import PenempatanGudang
 from tests.pg.test_permintaan_empat_langkah import pabrik
 from app.services import permintaan_pk as M,pengiriman_pk as S
 from app.web.pengiriman_pk import router
 from app.web.deps import pengguna_aksi
 import httpx
 async with database.SessionLocal()as db:
  w=await db.get(Warehouse,1);w.nama_gudang='Gudang 1 - Sintetis';db.add(Warehouse(id=2,nama_gudang='Gudang 2 - Sintetis',kode_fungsi='g2',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=int(os.environ['HMU_COMPANY_ID']),lokasi_pabrik_id=1));await db.commit()
 async with database.SessionLocal()as db:await db.execute(text("SELECT setval(pg_get_serial_sequence('users','id'),(SELECT max(id)FROM users))"));await db.commit()
 fixture=await pabrik.__wrapped__(database.SessionLocal,SimpleNamespace(id=1),SimpleNamespace(id=1))
 async with database.SessionLocal()as db:r=await M.minta(db,user=await db.get(User,fixture['op2']),kode_proses=fixture['lot'],berat=100);rid=r.id
 web=FastAPI();web.include_router(router)
 async def actor(uid):
  async with database.SessionLocal()as db:return await db.get(User,uid)
 async def fingerprint():
  async with database.SessionLocal()as db:
   result={}
   names=list(await db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public'ORDER BY tablename")))
   for name in names:
    assert name.replace('_','').isalnum();result[name]=list((await db.execute(text('SELECT count(*),md5(coalesce(string_agg(md5(row_to_json(x)::text),\'\'ORDER BY md5(row_to_json(x)::text)),\'\'))FROM "'+name+'"x'))).one())
   return result
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web),base_url='http://fixture',trust_env=False)as c:
  admin=await actor(fixture['admin']);web.dependency_overrides[pengguna_aksi]=lambda:admin
  z=await c.post('/api/transfer-bertahap/setujui',json=dict(items=[dict(permintaan_id=rid,berat_kg='100',tujuan='ditumpuk')]));assert z.status_code==200,z.text
  operator=await actor(fixture['op1']);web.dependency_overrides[pengguna_aksi]=lambda:operator
  payload=dict(items=[dict(permintaan_id=rid,berat_kg='60')],kunci='a'*32)
  first=await c.post('/api/transfer-bertahap/pengiriman',json=payload);assert first.status_code==200,first.text
  async with database.SessionLocal()as db:
   assert await db.scalar(select(func.sum(InternalTransfer.berat_kg)))==60
   assert await S.sisa(db,await db.get(PermintaanPk,rid))==40
  before=await fingerprint();retry=await c.post('/api/transfer-bertahap/pengiriman',json=payload);assert retry.status_code==200 and retry.json()['id']==first.json()['id'] and retry.json()['ulang'] and await fingerprint()==before,retry.text
  second=await c.post('/api/transfer-bertahap/pengiriman',json=dict(items=[dict(permintaan_id=rid,berat_kg='40')],kunci='b'*32));assert second.status_code==200 and second.json()['id']!=first.json()['id'],second.text
 async with database.SessionLocal()as db:
  assert await db.scalar(select(func.sum(InternalTransfer.berat_kg)))==100
  assert await db.scalar(select(func.count()).select_from(InternalTransfer))==2
  r=await db.get(PermintaanPk,rid);assert r.berat_setuju_kg==100 and r.berat_final_kg==100 and r.status=='selesai'
  assert await db.scalar(text('SELECT count(*)FROM timbangan_transaksi'))==0
  assert await db.scalar(text('SELECT count(*)FROM pengiriman_pk WHERE tiket_id IS NOT NULL OR pakai_kendaraan'))==0
 print('RESULT='+json.dumps(dict(approved_kg=100,first_kg=60,new_movement_kg=40,retry_all_tables_unchanged=True,transfer_count=2,total_transferred_kg=100,ticket_count=0,original_approval_kept=True,entry='/api/transfer-bertahap/pengiriman',auth='synthetic dependency override; existing role checks, not session/CSRF UI proof',production=False)))
async def main():
 if os.getenv('TRANSFER_FIXTURE'):await transfer_control();await database.engine.dispose();return
 if os.getenv('PARTIAL_FIXTURE'):await partial();await database.engine.dispose();return
 import uvicorn
 sock=socket.socket(fileno=int(os.environ['UJI_HTTP_FD']));sock.setblocking(False)
 await uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3)).serve(sockets=[sock])
if __name__=='__main__':asyncio.run(main())
