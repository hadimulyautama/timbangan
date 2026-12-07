"""Canonical synthetic rows only; refuse reseeding a populated fixture."""
import asyncio,json,sys,datetime
import common as C
from sqlalchemy import select,text,update
from app.models import Supplier,Pelanggan,User
from hmu_core import Perusahaan,ProdukAplikasiPerusahaan,Warehouse
from app.timbangan.models import TimbanganTransaksi,TimbanganPenimbangan,TimbanganPemeriksaan
from hmu_identitas.ruang_data import KUNCI
async def main():
 assert not (C.ROOT/'evidence'/f'{C.tenant}-seed-snapshot.json').exists(),'Seed receipt exists; do not repeat'
 async with C.Session() as db:
  tickets=await db.scalar(text('SELECT count(*) FROM timbangan_transaksi'));accounts=await db.scalar(text('SELECT count(*) FROM timbangan_akun'))
  assert tickets in (0,2003) and accounts in (0,3)
 if tickets==0:
  async with C.Session() as db:
   db.add(Perusahaan(id=C.cfg['company'],kode=C.tenant,nama='Perusahaan Sintetis '+C.tenant));await db.flush();db.add(ProdukAplikasiPerusahaan(company_id=C.cfg['company'],produk='teraflow',aktif=True,warisan=True))
   await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),dict(k=KUNCI,v=json.dumps(dict(company_id=C.cfg['company'],ruang_id=C.cfg['room'],sesi_lama_sampai=0))))
   db.add_all([Warehouse(nama_gudang='Gudang 1 Sintetis',kode_fungsi='g1'),Warehouse(nama_gudang='Gudang 2 Sintetis',kode_fungsi='g2'),User(nama='Operator Sintetis',role='operator',status='aktif')]);await db.commit()
   await C.service.pastikan_jenis(db)
  from tests.pg.test_batas_laporan_pg import isi
  await isi(C.Session,2000)
 async with C.Session() as db:
  assert not await db.scalar(text("SELECT 1 FROM setelan_pabrik WHERE kunci='jenis_hasil_samping:broken'")), 'Enrichment committed; capture snapshot instead of repeating'
  for s in await db.scalars(select(Supplier)):s.nama_supplier=f"{C.tenant} {s.nama_supplier}"
  customer=Pelanggan(nama_pelanggan='Pelanggan '+C.tenant);db.add(customer);await db.flush()
  await db.execute(text('UPDATE timbangan_transaksi SET tanggal=CURRENT_DATE-(id%30)::integer'))
  await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id%4==0).values(arah='KELUAR',jenis_kode='BERAS',supplier_id=None,pelanggan_id=customer.id))
  await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id%7==0).values(arah='TRANSFER',jenis_kode='TRANSFER',lintasan_transfer={'versi':1,'asal':{'gudang_id':1,'nama':'Gudang Lama'},'tujuan':{'pilihan':'silo:1','gudang_id':2,'silo_id':1,'nama':'Silo Tersimpan'}}))
  await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id%9==0).values(arah='RETUR_MASUK',jenis_kode='RETUR_PELANGGAN'))
  await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id%11==0).values(arah='RETUR_KELUAR',jenis_kode='RETUR_SUPPLIER'))
  await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(arah='BEBAS',jenis_kode='BEBAS',cara_timbang='PARTAI',timbang1_kg=3.123,timbang2_kg=None,berat_barang_kg=3.123,status_tiket='TERBUKA'))
  db.add_all([TimbanganPenimbangan(transaksi_id=5,urutan=1,berat_kg=1.111),TimbanganPenimbangan(transaksi_id=5,urutan=2,berat_kg=2.012),TimbanganPemeriksaan(transaksi_id=7,status='DIBUKA'),TimbanganPemeriksaan(transaksi_id=7,status='SELESAI')])
  for code,name,active in [('broken','Broken nama baru',True),('hs_0123456789abcde','Samping khusus '+C.tenant,True),('menir','Menir lama',False)]:
   await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),dict(k='jenis_hasil_samping:'+code,v=json.dumps(dict(kode=code,nama=name,aktif=active,bentuk='curah'))))
  await db.commit()
  columns=list((await db.execute(text("SELECT table_name,column_name,data_type,column_default FROM information_schema.columns WHERE table_name IN ('kiriman_keluar','outgoing_records','outgoing_items') AND is_nullable='NO' AND column_default IS NULL ORDER BY table_name,ordinal_position"))).mappings())
  (C.ROOT/'evidence'/f'{C.tenant}-shipping-columns.json').write_text(json.dumps([dict(r) for r in columns],indent=2))
 C.protect();out=await C.snapshot();(C.ROOT/'evidence'/f'{C.tenant}-seed-snapshot.json').write_text(json.dumps(out,indent=2));print(C.tenant,'seeded',len(out),'tables',flush=True)
 await C.close()
asyncio.run(main())
