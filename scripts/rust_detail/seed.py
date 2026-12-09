"""Small synthetic boundary cases, never accepted outside owned loopback fixture."""
import asyncio,json
from datetime import datetime,timezone,timedelta
from decimal import Decimal
import common_detail as C
from sqlalchemy import select,insert,text
from app.timbangan.models import TimbanganTransaksi,TimbanganPenimbangan,TimbanganMuatan,TimbanganCetak,TimbanganPemeriksaan
async def main():
 path=C.ROOT/'evidence'/f'{C.tenant}-detail-seed.json';assert not path.exists(),'Already seeded'
 C.protect()
 async with C.Session() as db:
  source=dict((await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.id==5))).mappings().one())
  ids={}
  for n,kind in enumerate(('open','finished','void','closed','locked','inspection','integrated','jasa','free-name','many')):
   row={k:v for k,v in source.items() if k not in ('id','kode','kunci_kiriman')}
   row.update(tanggal=datetime(2026,12,9,tzinfo=timezone.utc).date(),timbang2_kg=None,timbang2_waktu=None,timbang2_waktu_sistem=None,kode=f'DETAIL-{C.tenant}-{kind}',pihak_nama=f'Pihak {C.tenant} '+kind,supplier_id=None,pelanggan_id=None,lintasan_transfer=None,pengiriman_snapshot=None,pengiriman_pk_id=None,
              timbang1_kg=Decimal('50.135'),berat_barang_kg=Decimal('50.135'),status_tiket='TERBUKA' if kind in ('open','many') else 'SELESAI',status_transaksi='VOID' if kind=='void' else 'AKTIF',
              catatan='<script>fixture-only</script>\nTidak boleh dieksekusi',jumlah_revisi=2,jasa=kind=='jasa',terkunci=kind=='locked',
              timbang1_waktu=datetime(2026,12,8,23,59,59,tzinfo=timezone.utc),timbang1_waktu_sistem=datetime(2026,12,8,23,59,59,tzinfo=timezone.utc))
   if kind in ('jasa','free-name'):row.update(arah='MASUK',jenis_kode='GABAH_KERING',jasa=True)
   if kind=='jasa':row['pelanggan_id']=await db.scalar(text('SELECT id FROM pelanggan WHERE nama_pelanggan=:n ORDER BY id LIMIT 1'),dict(n='Pelanggan '+C.tenant))
   if kind=='closed':row.update(status_tiket='DITUTUP_PAKSA',tutup_paksa_alasan='Alasan sintetis')
   if kind=='void':row['void_alasan']='Pembatalan fixture'
   if kind=='integrated':row['pengiriman_pk_id']=123
   if kind=='free-name':row.update(jasa=True,supplier_id=None,pelanggan_id=None,pihak_nama='Pelanggan baru '+C.tenant)
   i=await db.scalar(insert(TimbanganTransaksi).values(**row).returning(TimbanganTransaksi.id));ids[kind]=i
   if kind=='many':weights=[Decimal('0.010')]*99+[Decimal('49.145')]
   else:weights=[Decimal('50.125'),Decimal('0.010')]
   await db.execute(insert(TimbanganPenimbangan),[dict(transaksi_id=i,urutan=j+1,berat_kg=w,waktu=datetime(2026,12,8,23,59,59,tzinfo=timezone.utc),catatan='Langkah '+str(j+1)) for j,w in enumerate(weights)])
   await db.execute(insert(TimbanganMuatan),[dict(transaksi_id=i,urutan=1,jenis_kode=row['jenis_kode'],jumlah_karung=1,tara_per_karung_kg=Decimal('0.1234'),berat_acuan_kg=Decimal('50.135'),nomor_acuan='NOTA-FIXTURE',catatan='Catatan muatan')])
   if kind=='inspection':db.add(TimbanganPemeriksaan(transaksi_id=i,status='DIBUKA'))
   if kind=='finished':db.add(TimbanganCetak(transaksi_id=i,urutan=1,format='80MM',ulang=False,revisi=2,alasan='Fixture',waktu=datetime(2026,12,9,0,0,tzinfo=timezone.utc)))
  await db.flush()
  # The source row comes from an old mixed history fixture. Clear its truck
  # results for open Partai; generate finished snapshots with the canonical
  # Native calculation helpers, not inherited or invented aggregate numbers.
  for ident in ids.values():
   t=await db.get(TimbanganTransaksi,ident)
   t.tara_lain_kg=0
   if t.status_tiket!='SELESAI':
    C.service._kosongkan_hasil(t)
   else:
    from app.timbangan import logic
    import math
    aturan=await C.service.aturan_untuk(db,t.jenis_kode)
    C.service._jumlahkan_partai(t)
    t.berat_bermuatan_kg=t.timbang1_kg;t.berat_kosong_kg=None
    C.service._terapkan_hasil(t,logic.hitung(aturan=aturan,berat_bermuatan_kg=t.timbang1_kg,berat_kosong_kg=None,muatan=C.service._baris_logic(t.muatan),tara_lain_kg=0,kapasitas_kg=math.inf))
    t.timbang2_kg=None;t.timbang2_waktu=datetime(2026,12,9,0,0,tzinfo=timezone.utc);t.timbang2_waktu_sistem=t.timbang2_waktu
  await db.commit()
  for i in ids.values():
   assert (await db.execute(text('SELECT timbang1_kg=(SELECT sum(berat_kg) FROM timbangan_penimbangan WHERE transaksi_id=t.id) FROM timbangan_transaksi t WHERE id=:id'),dict(id=i))).scalar_one()
 C.receipt(path.name,dict(ids=ids,synthetic=True,derived_snapshots="Native _kosongkan_hasil / logic.hitung / _terapkan_hasil; no inherited truck results"))
 await C.close()
asyncio.run(main())
