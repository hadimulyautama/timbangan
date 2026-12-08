"""Dua sumber metadata harus selalu berasal dari satu keadaan yang commit."""
import asyncio,json
import common_master as C
from sqlalchemy import select,text
from app.timbangan.models import TimbanganJenis
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();account=pairs[0][0]
 key='jenis_hasil_samping:broken'
 async with C.Session() as db:
  old=dict((await db.execute(select(TimbanganJenis.__table__).where(TimbanganJenis.kode=='BROKEN'))).mappings().one())
  raw=await db.scalar(text('SELECT nilai FROM setelan_pabrik WHERE kunci=:k'),dict(k=key))
 original=json.loads(raw);allowed={(original['nama'],float(old['tara_tetap_kg'])),('Snapshot A',3.1111),('Snapshot B',3.2222)};seen=[]
 async def writer():
  for i in range(24):
   name,weight=('Snapshot A',3.1111) if i%2==0 else ('Snapshot B',3.2222)
   async with C.Session() as db:
    await db.execute(text("UPDATE timbangan_jenis SET tara_tetap_kg=:w WHERE kode='BROKEN'"),dict(w=weight))
    await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),dict(k=key,v=json.dumps({**original,'nama':name})))
    await db.commit()
   await asyncio.sleep(.003)
 async def read():
  for _ in range(12):
   async with C.Session() as db:
    result=await C.module.baca(db,account);assert result is not None
    value=(result.aturan('BROKEN').nama,result.tara['BROKEN']);assert value in allowed,('mixed metadata snapshot',value)
    seen.append(value)
 try:
  await asyncio.gather(writer(),read(),read())
 finally:
  async with C.Session() as db:
   await db.execute(TimbanganJenis.__table__.update().where(TimbanganJenis.id==old['id']).values(**old))
   await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),dict(k=key,v=raw));await db.commit()
  assert before==await C.snapshot();await C.close(pairs)
 C.receipt('master-snapshot-race.json',dict(reads=len(seen),atomic_updates=24,one_committed_state_only=True,business_restored=True,production=False))
 print('Master concurrent committed snapshot PASS',flush=True)
asyncio.run(main())
