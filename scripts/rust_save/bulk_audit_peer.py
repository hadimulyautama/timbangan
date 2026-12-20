"""Private audit only; execute unchanged PF188 services on disposable DB."""
import supplier_effective_peer as P
import os,json,asyncio
from pathlib import Path
from decimal import Decimal
from sqlalchemy import select,text,func
from app import database
from app.models import User,OutgoingRecord,OutgoingItem,CustomerReturn,CustomerReturnItem,ByproductStock
from app.penggilingan.inventory.models import ReturRincian,ReturPemeriksaanLog
from app.services import retur_pengajuan as R,retur_penerimaan as W,retur_detail_timbang as D
f=Path(os.environ['BULK_AUDIT_FILE']);meta=json.loads(f.read_text());tid=meta['ticket'];op=os.environ['BULK_AUDIT_OPERATION']
async def main():
 if op=='prepare':
  async with database.SessionLocal()as db:
   item=await db.get(OutgoingItem,910);item.item_type='byproduct_curah';item.berat_kg=50;item.berat_perintah_kg=50;item.jenis_byproduct='bekatul';item.jumlah_karung=None
   origin=await db.get(OutgoingRecord,910);origin.status='selesai';origin.timbangan_transaksi_id=None;await db.flush()
   r=await R.simpan(db,pengiriman_id=910,tiket_id=tid,jumlah={910:'20'},pelaku_id=2);meta['proposal']=r.id;assert r.status_pemeriksaan=='menunggu_timbang';assert r.muatan[0]['jumlah_karung']==0;await db.commit()
  async with database.SessionLocal()as db:
   items,used=await R.sisa_asal(db,910);assert used[910]['kg']==20 and used[910]['diterima_kg']==0 and used[910]['karung']==0
   for qty,allowed in [('31',False),('30',True)]:
    try:x=await R.susun_muatan(db,items,used,{910:qty});assert allowed and Decimal(x[0]['berat_kg'])==30
    except ValueError:assert not allowed
   try:await R.simpan(db,pengiriman_id=910,tiket_id=meta['wrong_customer'],jumlah={910:'1'},pelaku_id=2)
   except ValueError as err:assert 'pelanggan'in str(err);await db.rollback()
   else:raise AssertionError('wrong customer accepted')
  async with database.SessionLocal()as db:
   r=await db.get(ReturRincian,meta['proposal']);assert await W.periksa_dan_terima(db,r.id)is None;await db.commit()
  meta['prepared']=dict(original_kg=50,pending_kg=20,remaining_kg=30,stock_bags=0,receipt_count=0,over_quota_31_rejected=True,remaining_30_allowed=True,wrong_customer_rejected=True)
 elif op=='reject-duplicate-proposal':
  async with database.SessionLocal()as db:
   try:await R.simpan(db,pengiriman_id=910,tiket_id=tid,jumlah={910:'20'},pelaku_id=2)
   except ValueError as err:assert 'terhubung'in str(err);await db.rollback()
   else:raise AssertionError('second proposal accepted')
  meta['duplicate_proposal_rejected']=True
 elif op=='accept':
  async with database.SessionLocal()as db:
   receipt=await W.periksa_dan_terima(db,meta['proposal']);assert receipt is not None;meta['receipt']=receipt.id;await db.commit()
  async with database.SessionLocal()as db:
   used=(await R.sisa_asal(db,910))[1][910];assert used['kg']==used['diterima_kg']==20 and used['karung']==used['diterima_karung']==0
   assert await db.scalar(select(func.count()).select_from(CustomerReturn))==1
   items=list(await db.scalars(select(CustomerReturnItem).where(CustomerReturnItem.customer_return_id==meta['receipt'])));assert len(items)==1 and items[0].jumlah_karung==0 and items[0].berat_total_kg==20
   stock=await db.scalar(select(ByproductStock).where(ByproductStock.source_type=='retur',ByproductStock.source_id==meta['receipt']));assert stock.berat_kg==20
   assert(await db.get(OutgoingItem,910)).berat_kg==50;await db.rollback()
  meta['accepted']=dict(original_kg=50,receipt_kg=20,stock_kg=20,stock_bags=0,remaining_kg=30,receipt_count=1)
 elif op=='manual-held':
  async with database.SessionLocal()as db:
   receipt=await W.periksa_dan_terima(db,meta['proposal']);assert receipt is None;await db.commit()
  async with database.SessionLocal()as db:
   r=await db.get(ReturRincian,meta['proposal']);assert r.wajib_manual and r.customer_return_id is None;assert await db.scalar(select(func.count()).select_from(CustomerReturn))==0
  meta['manual_held']=True
 elif op=='retry':
  async with database.SessionLocal()as db:
   receipt=await W.periksa_dan_terima(db,meta['proposal']);assert receipt.id==meta['receipt'];await db.commit()
  meta['retry_same_receipt']=True
 else:raise AssertionError(op)
 f.write_text(json.dumps(meta,indent=2));print('RESULT='+json.dumps(meta));await database.engine.dispose()
if __name__=='__main__':asyncio.run(main())
