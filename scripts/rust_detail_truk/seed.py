"""Synthetic truck snapshots derived by the retained Native calculation."""
import asyncio,json
from datetime import timedelta
from decimal import Decimal
import common_detail as C
from sqlalchemy import select,insert,func
from app.timbangan.models import TimbanganTransaksi,TimbanganMuatan,TimbanganPemeriksaan,TimbanganCetak
from app.models import Pelanggan
async def main():
 C.protect();path=C.ROOT/'evidence'/f'{C.tenant}-truk-seed.json';assert not path.exists(),'Do not reseed'
 async with C.Session() as db:
  source=dict((await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.id==5))).mappings().one());now=C.service.sekarang()
  owner=await db.scalar(select(Pelanggan.id).where(Pelanggan.nama_pelanggan=='Pelanggan '+C.tenant));assert owner
  # Shared Partai fixtures already own a linked-shipping reference. Keep this
  # synthetic unsupported truck distinct without weakening the unique guard.
  linked_ref=(await db.scalar(select(func.max(TimbanganTransaksi.pengiriman_pk_id))) or 0)+1
  ids={}
  for n,kind in enumerate(('open','finished','single','void','closed','locked','inspection','integrated','masuk','shipping','small','other-tare','many-cargo','open-saved')):
   row={k:v for k,v in source.items() if k not in ('id','kode','kunci_kiriman')}
   row.update(kode=f'TRUK-{C.tenant}-{kind}',tanggal=now.date(),created_at=now-timedelta(hours=200 if kind=='locked' else 1),arah='BEBAS',jenis_kode='BEBAS',jasa=False,cara_timbang='SEKALI' if kind in ('single','small') else 'DUA_KALI',supplier_id=None,pelanggan_id=owner,pihak_nama=None,nomor_polisi=f'W {6000+n} UI',nama_sopir='Sopir Sintetis',aturan_snapshot=None,lintasan_transfer=None,pengiriman_snapshot=None,pengiriman_pk_id=None,
    timbang1_kg=Decimal('0.010') if kind=='small' else Decimal('50.135') if kind=='single' else Decimal('15000.125'),timbang2_kg=None if kind in ('open','closed','single','small') else Decimal('5000.010'),timbang1_waktu=now-timedelta(hours=1),timbang1_waktu_sistem=now-timedelta(hours=1),timbang2_waktu=None if kind in ('open','closed','single','small') else now,timbang2_waktu_sistem=None if kind in ('open','closed','single','small') else now,
    status_tiket='TERBUKA' if kind in ('open','open-saved') else 'DITUTUP_PAKSA' if kind=='closed' else 'SELESAI',status_transaksi='VOID' if kind=='void' else 'AKTIF',void_alasan='Pembatalan sintetis' if kind=='void' else None,tutup_paksa_alasan='Truk sudah pergi' if kind=='closed' else None,terkunci=kind=='locked',jumlah_revisi=2,catatan='<script>fixture-only</script>\nCatatan truk',tara_lain_kg=Decimal('1.500') if kind=='other-tare' else 0)
   if kind=='integrated':row['pengiriman_pk_id']=linked_ref
   if kind=='masuk':row.update(arah='MASUK',jenis_kode='GABAH_KERING',pelanggan_id=None,pihak_nama='Pihak '+C.tenant)
   if kind=='shipping':row.update(arah='KELUAR',jenis_kode='BERAS',timbang1_kg=Decimal('5000.010'),timbang2_kg=Decimal('15000.125'))
   ident=await db.scalar(insert(TimbanganTransaksi).values(**row).returning(TimbanganTransaksi.id));ids[kind]=ident
   await db.execute(insert(TimbanganMuatan).values(transaksi_id=ident,urutan=1,jenis_kode=row['jenis_kode'],jumlah_karung=1 if kind in ('small','single') else 2,tara_per_karung_kg=0 if kind=='small' else Decimal('0.1254'),berat_acuan_kg=0,nomor_acuan='DOK-UJI',catatan='Muatan sintetis'))
   if kind=='many-cargo':await db.execute(insert(TimbanganMuatan).values(transaksi_id=ident,urutan=2,jenis_kode='BEBAS',jumlah_karung=3,tara_per_karung_kg=Decimal('0.0100'),berat_acuan_kg=0,nomor_acuan='DOK-2',catatan='Muatan kedua'))
   if kind=='inspection':db.add(TimbanganPemeriksaan(transaksi_id=ident,status='DIBUKA'))
   if kind=='finished':db.add(TimbanganCetak(transaksi_id=ident,urutan=1,format='80MM',ulang=False,revisi=2,alasan='Fixture',waktu=now))
  await db.flush()
  from app.timbangan import logic
  for ident in ids.values():
   t=await db.get(TimbanganTransaksi,ident);aturan=await C.service.aturan_untuk(db,t.jenis_kode);t.aturan_snapshot=json.dumps(aturan.__dict__,default=str)
   if t.status_tiket!='SELESAI':C.service._kosongkan_hasil(t)
   else:
    t.berat_bermuatan_kg,t.berat_kosong_kg=C.service._bermuatan_dan_kosong(t.arah,t.timbang1_kg,t.timbang2_kg)
    C.service._terapkan_hasil(t,logic.hitung(aturan=aturan,berat_bermuatan_kg=t.berat_bermuatan_kg,berat_kosong_kg=t.berat_kosong_kg,muatan=C.service._baris_logic(t.muatan),tara_lain_kg=t.tara_lain_kg))
  await db.commit()
 C.receipt(path.name,dict(ids=ids,synthetic=True,calculation='Native _bermuatan_dan_kosong + logic.hitung + _terapkan_hasil'))
 await C.close()
asyncio.run(main())
