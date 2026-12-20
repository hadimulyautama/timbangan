import supplier_effective_peer as P
import os,json,asyncio
from pathlib import Path
from decimal import Decimal
from sqlalchemy import select,func
from app import database
from app.database import now_local
from app.models import PackagingMaterial,PackageSize,ProductSku,KemasanTara,OutgoingRecord,OutgoingItem,FinishedGoodsStock,CustomerReturn,CustomerReturnItem
from app.services import retur_pengajuan as R,retur_penerimaan as W
from app.penggilingan.inventory.models import ReturRincian
f=Path(os.environ['BULK_VARIANT']);d=json.loads(f.read_text());op=os.environ['VARIANT_OPERATION'];index=d['index'];tid=d['ticket'];ident=910+index;kind=d['kind'];physical=d['physical']
async def main():
 if op=='prepare':
  async with database.SessionLocal()as db:
   if index==0:
    db.add(PackagingMaterial(id=9001,kode='candidate-bulk',nama='Wadah sintetis',aktif=True));db.add(PackageSize(id=9001,ukuran_kg=50,aktif=True));await db.flush();db.add(KemasanTara(packaging_material_id=9001,package_size_id=9001,tara_per_karung_kg=Decimal('.1')));db.add(ProductSku(id=9001,kategori='beras_putih',packaging_material_id=9001,package_size_id=9001,aktif=True));await db.flush()
    origin=await db.get(OutgoingRecord,ident);origin.status='selesai';item=await db.get(OutgoingItem,ident);item.item_type=kind;item.product_sku_id=9001;item.jenis_byproduct=None;item.jumlah_karung=1;item.berat_kg=50;item.berat_perintah_kg=50
   else:
    now=now_local();db.add(OutgoingRecord(id=ident,kode='OUT-CANDIDATE-'+str(ident),pelanggan_id=1,nama_pembeli='Pelanggan sintetis',tanggal=now.date(),waktu=now,input_by=1,status='selesai',warehouse_id=2));await db.flush();db.add(OutgoingItem(id=ident,outgoing_record_id=ident,item_type=kind,product_sku_id=9001,jumlah_karung=1 if kind=='finished_goods'else None,berat_kg=50,berat_perintah_kg=50));await db.flush()
   r=await R.simpan(db,pengiriman_id=ident,tiket_id=tid,jumlah={ident:'20'},pelaku_id=2,bentuk_item={ident:'curah'},karung_item={ident:physical});d['proposal']=r.id;await db.commit()
 elif op=='receive':
  async def receive():
   async with database.SessionLocal()as db:r=await W.periksa_dan_terima(db,d['proposal']);assert r;await db.commit();return r.id
  ids=await asyncio.gather(receive(),receive());assert ids[0]==ids[1];d['receipt']=ids[0]
  async with database.SessionLocal()as db:
   item=await db.scalar(select(CustomerReturnItem).where(CustomerReturnItem.customer_return_id==ids[0]));stock=await db.get(FinishedGoodsStock,item.finished_goods_stock_id);origin=await db.get(OutgoingItem,ident)
   assert item.berat_total_kg==stock.berat_total_kg==20 and item.jumlah_karung==stock.jumlah_karung==0 and stock.curah_kemas_ulang and not stock.kemasan_mengurangi_stok and origin.berat_kg==50
   assert await db.scalar(select(func.count()).select_from(CustomerReturn).where(CustomerReturn.timbangan_transaksi_id==tid))==1
   used=(await R.sisa_asal(db,ident))[1][ident];assert used['kg']==20 and used['karung']==0
  d['proof']=dict(source_kg=50,receipt_kg=20,stock_kg=20,intact_stock_bags=0,remaining_kg=30,parallel_receipt_ids=ids,same_ticket=tid)
 else:raise AssertionError(op)
 f.write_text(json.dumps(d));print('RESULT='+json.dumps(d));await database.engine.dispose()
if __name__=='__main__':asyncio.run(main())
