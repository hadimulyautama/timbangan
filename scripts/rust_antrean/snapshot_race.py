"""Concurrent fixture correction while a page waits on its step relation."""
import asyncio,os,time
import common_antrean as C
from sqlalchemy import text,select,update
from app.timbangan.models import TimbanganTransaksi
async def main():
 C.protect();pairs=await C.clients();await C.reader.mulai();before=await C.snapshot();report=[]
 try:
  actor,c=pairs[0]
  async with C.Session() as db:old=dict((await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.id==5))).mappings().one())
  for flag in ('0','1'):
   os.environ['TERAFLOW_RUST_ANTREAN']=flag;baseline=(await c.get(C.API)).json()
   assert any(b['id']==5 for b in baseline['baris']),'Chosen race row must be on first page'
   async with C.Session() as lock:
    tx=await lock.begin();await lock.execute(text('LOCK TABLE timbangan_penimbangan IN ACCESS EXCLUSIVE MODE'))
    pending=asyncio.create_task(c.get(C.API));seen=False
    try:
     for _ in range(60):
      async with C.Session() as obs:
       seen=bool(await obs.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE datname=current_database() AND wait_event_type='Lock' AND query LIKE '%timbangan_penimbangan%')")))
      if seen:break
      await asyncio.sleep(.01)
     assert seen,'No proof reader reached blocked page stage'
     async with C.Session() as writer:await writer.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(status_tiket='SELESAI'));await writer.commit()
    finally:await tx.rollback()
    response=await pending;assert response.status_code==200 and response.json()==baseline
   following=(await c.get(C.API)).json();assert following['total']==baseline['total']-1 and not any(b['id']==5 for b in following['baris'])
   async with C.Session() as writer:await writer.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**old));await writer.commit()
   report.append(dict(reader=flag,count_rows_snapshot_equal=True,next_request_fresh=True,blocked_stage_observed=seen))
  assert before==await C.snapshot();C.receipt('antrean-snapshot-race.json',dict(cases=report,business_unchanged=True))
 finally:await C.close(pairs)
asyncio.run(main())
