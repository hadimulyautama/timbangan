"""A fixture cancellation during a blocked relation read cannot split the snapshot."""
import asyncio,os,json
import common_detail as C
from sqlalchemy import select,text,update
from app.timbangan.models import TimbanganTransaksi
async def main():
 C.protect();pairs=await C.clients();await C.reader.mulai();before=await C.snapshot();report=[]
 ident=json.loads((C.ROOT/'evidence'/f'{C.tenant}-detail-seed.json').read_text())['ids']['open']
 try:
  actor,c=pairs[0]
  async with C.Session() as db:old=dict((await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.id==ident))).mappings().one())
  for flag in ('0','1'):
   os.environ['TERAFLOW_RUST_DETAIL']=flag;baseline=(await c.get(C.API,params={'id':ident})).json()
   async with C.Session() as lock:
    tx=await lock.begin();await lock.execute(text('LOCK TABLE timbangan_penimbangan IN ACCESS EXCLUSIVE MODE'));pending=asyncio.create_task(c.get(C.API,params={'id':ident}));seen=False
    try:
     for _ in range(60):
      async with C.Session() as obs:seen=bool(await obs.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE datname=current_database() AND wait_event_type='Lock' AND query LIKE '%timbangan_penimbangan%')")))
      if seen:break
      await asyncio.sleep(.01)
     assert seen,'No blocked relation read observed'
     async with C.Session() as writer:await writer.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==ident).values(status_transaksi='VOID',void_alasan='Concurrent synthetic cancellation'));await writer.commit()
    finally:await tx.rollback()
    r=await pending;assert r.status_code==200 and r.json()==baseline,'Split detail snapshot'
   following=(await c.get(C.API,params={'id':ident})).json();assert following['ticket']['status_transaksi']=='VOID' and not any(a['label']=='Koreksi' for a in following['actions'])
   async with C.Session() as writer:await writer.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==ident).values(**old));await writer.commit()
   report.append(dict(reader=flag,consistent_snapshot=True,next_request_fresh=True,blocked_stage_observed=True))
  assert before==await C.snapshot();C.receipt('detail-snapshot-race.json',dict(cases=report,business_unchanged=True))
 finally:await C.close(pairs)
asyncio.run(main())
