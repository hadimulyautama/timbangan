"""Printed linked detail delta: exact Native response, no fallback on success."""
import os,json,asyncio
from sqlalchemy import text,event
import supplier_effective_entry as S
from app.timbangan.detail.persistence import linked_pk as PK,linked_shipping as SH
from app.timbangan.models import TimbanganCetak
records=[];seen=set()
def record(case,**kw):
 records.append(dict(case=case,**kw));(S.OUT/f'linked-prints-{S.C}.json').write_text(json.dumps(records,indent=2))
async def seed(cases):
 async with S.Session()as db:
  ids=list(await db.scalars(text('SELECT id FROM timbangan_akun ORDER BY id LIMIT 2')));assert len(ids)==2
  for row in cases:
   for n,who in enumerate([ids[0],ids[1],None],1):
    db.add(TimbanganCetak(transaksi_id=row['ticket'],urutan=n,format='80MM'if n==1 else'NCR',ulang=n>1,revisi=n-1,alasan=None if n==1 else'Cetak ulang sintetis',oleh_id=who))
  await db.commit()
 record('synthetic-print-original-reprints-two-actors-and-null',tickets=len(cases))
async def install():
 for kind,module in [('pk',PK),('shipping',SH)]:
  original=module.read
  async def checked(ident,akun,kind=kind,module=module,original=original):
   want=await module.read_native(ident,akun)
   got=await original(ident,akun);reader=got.pop('_reader','native-readonly')
   assert got==want,dict(kind=kind,id=ident,expected=want,got=got)
   if got['state']=='detail'and os.getenv('TERAFLOW_RUST_LINKED_DETAIL','1')=='1'and module.enabled():
    assert reader=='laravel-rust',dict(kind=kind,id=ident,reader=reader,prints=got['ticket']['cetak'])
    prints=got['ticket']['cetak'];assert len(prints)==3 and all('oleh_id'not in p for p in prints)
    if kind=='pk':
     names=got['ticket']['transfer']['petugas_cetak'];assert len(names)==3 and names[0]['nama']and names[1]['nama']and names[2]['nama']is None,names
    if kind not in seen:
     seen.add(kind);oldnative=module.read_native;sql=[]
     async def never(*a,**kw):raise AssertionError('Printed ticket fell back')
     def listener(conn,cursor,statement,params,context,many):sql.append(statement)
     module.read_native=never;event.listen(S.B.engine.sync_engine,'before_cursor_execute',listener)
     try:
      repeats=await asyncio.gather(*(original(ident,akun)for _ in range(3)))
      assert all(r.pop('_reader')=='laravel-rust'and r==want for r in repeats)
      assert not any(any(n in q.lower()for n in('timbangan_transaksi','timbangan_cetak','timbangan_muatan','timbangan_penimbangan','timbangan_jenis'))for q in sql),sql
     finally:module.read_native=oldnative;event.remove(S.B.engine.sync_engine,'before_cursor_execute',listener)
     record('printed-parallel-response-exact-zero-Native-business-SQL',kind=kind)
     binary=os.environ['TERAFLOW_RUST_BIN'];await S.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(S.ROOT/'tools/reader111');await S.rr.mulai()
     try:
      old=await original(ident,akun);assert old.pop('_reader','native-readonly')=='native-readonly'and old==want
     finally:await S.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await S.rr.mulai()
     record('old111-binary-printed-fallback-same-public-body',kind=kind)
   got['_reader']=reader;return got
  module.read=checked
 record('printed-ticket-check-installed')
