"""Fixture owned only; results copied from canonical pre-seeded snapshots."""
import asyncio,json
import common_detail as C
from sqlalchemy import select,insert,func
from app.timbangan.models import TimbanganTransaksi,TimbanganMuatan,TimbanganPemeriksaan,TimbanganPenimbangan,TimbanganCetak
async def main():
 C.protect();path=C.ROOT/'evidence'/f'{C.tenant}-pemeriksaan-seed.json';assert not path.exists(),'Do not reseed'
 truk=json.loads((C.ROOT/'evidence'/f'{C.tenant}-truk-seed.json').read_text())['ids'];partai=json.loads((C.ROOT/'evidence'/f'{C.tenant}-detail-seed.json').read_text())['ids'];ids={}
 async with C.Session() as db:
  linked=(await db.scalar(select(func.max(TimbanganTransaksi.pengiriman_pk_id))) or 0)+1
  for kind in ('closed','nulls','unknown-category','unknown-status','open','duplicate','pending','masuk','shipping','integrated','void','partai'):
   source=truk['masuk'] if kind=='masuk' else truk['shipping'] if kind=='shipping' else partai['finished'] if kind=='partai' else truk['finished']
   row=dict((await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.id==source))).mappings().one());row={k:v for k,v in row.items() if k not in ('id','kode','kunci_kiriman')};row['kode']=f'EXAM-{C.tenant}-{kind}'
   if kind=='partai':row['arah']='BEBAS'
   if kind=='integrated':row['pengiriman_pk_id']=linked
   if kind=='void':row.update(status_transaksi='VOID',void_alasan='Pembatalan sintetis')
   if kind=='pending':row.update(status_tiket='TERBUKA',timbang2_kg=None,timbang2_waktu=None,berat_barang_kg=None)
   ident=await db.scalar(insert(TimbanganTransaksi).values(**row).returning(TimbanganTransaksi.id));ids[kind]=ident
   for model in (TimbanganMuatan,TimbanganPenimbangan,TimbanganCetak):
    for m in (await db.execute(select(model.__table__).where(model.transaksi_id==source))).mappings():
     values={k:v for k,v in m.items() if k!='id'};values['transaksi_id']=ident;await db.execute(insert(model).values(**values))
   for n in range(2 if kind=='duplicate' else 1):
    done=kind not in ('open','unknown-status');db.add(TimbanganPemeriksaan(transaksi_id=ident,status='TAK_DIKENAL' if kind=='unknown-status' else 'SELESAI' if done else 'DIBUKA',kategori_hasil=None if kind=='nulls' else 'KODE_BARU' if kind=='unknown-category' else 'PERLU_TINDAK_LANJUT' if done else None,catatan_resolusi=None if kind in ('open','nulls') else 'Temuan <script>fixture-only</script>\nBaris kedua',ditutup_pada=C.service.sekarang() if done and kind!='nulls' else None,dilaporkan_ke=None if kind=='nulls' else 'Penanggung jawab sintetis',langkah_ulang_timbang='PRIVATE-STEP-ONLY',langkah_lapor='PRIVATE-STEP-ONLY'))
  await db.commit()
 C.receipt(path.name,dict(ids=ids,synthetic=True,weights='Copied from retained canonical fixture snapshots; reader does not calculate'))
 await C.close()
asyncio.run(main())
