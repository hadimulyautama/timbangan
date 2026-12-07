"""Observe native READ COMMITTED statement snapshots with a real row-fetch barrier."""
import asyncio,json,os,re
import common as C
from sqlalchemy import text
import asyncpg

async def connect():
 return await asyncpg.connect(C.cfg['url'].replace('postgresql+asyncpg://','postgresql://'))
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();results=[]
 writer=await connect();lock=await connect();observer=await connect()
 try:
  columns=await writer.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='suppliers' ORDER BY ordinal_position")
  await writer.execute('ALTER TABLE suppliers RENAME TO rust_fixture_suppliers')
  fields=','.join('rust_fixture_barrier(s.nama_supplier) AS nama_supplier' if r['column_name']=='nama_supplier' else 's."'+r['column_name']+'"' for r in columns)
  await writer.execute("CREATE FUNCTION rust_fixture_barrier(v text) RETURNS text LANGUAGE plpgsql AS $$ BEGIN PERFORM pg_advisory_xact_lock_shared(742619837); RETURN v; END $$")
  await writer.execute('CREATE VIEW suppliers AS SELECT '+fields+' FROM rust_fixture_suppliers s')
  for change in ('insert','cancel'):
   outputs=[]
   for backend in ('native','laravel-rust'):
    os.environ['TERAFLOW_RUST_RIWAYAT']='1' if backend=='laravel-rust' else '0'
    await lock.execute('BEGIN');await lock.execute('SELECT pg_advisory_xact_lock(742619837)')
    task=asyncio.create_task(pairs[0][1].get('/timbangan/transaksi?per_halaman=20'))
    try:
     for _ in range(200):
      rows=await observer.fetch("SELECT query FROM pg_stat_activity WHERE datname=current_database() AND wait_event_type='Lock' AND wait_event='advisory' AND query ILIKE 'SELECT%timbangan_transaksi%' ")
      if rows:break
      await asyncio.sleep(.005)
     else:raise AssertionError('Page-fetch barrier was not reached')
     assert not task.done(),'Request completed before row fetch'
     if change=='insert':
      await writer.execute("INSERT INTO timbangan_transaksi SELECT (jsonb_populate_record(NULL::timbangan_transaksi,to_jsonb(t)||jsonb_build_object('id',900001,'kode','RUST-CONCURRENT','tanggal',(SELECT max(tanggal) FROM timbangan_transaksi),'supplier_id',1,'pelanggan_id',NULL))).* FROM timbangan_transaksi t WHERE id=1",timeout=2)
     else:
      old=await writer.fetchval('SELECT status_transaksi FROM timbangan_transaksi WHERE id=1980')
      await writer.execute("UPDATE timbangan_transaksi SET status_transaksi='VOID' WHERE id=1980")
     await lock.execute('ROLLBACK');r=await task
     assert r.status_code==200 and r.headers['X-TeraFlow-Riwayat-Reader']==backend
     assert 'data-riwayat-id="900001"' not in r.text  # SELECT snapshot predates the commit.
     after=await pairs[0][1].get('/timbangan/transaksi?per_halaman=20')
     assert after.status_code==200 and after.headers['X-TeraFlow-Riwayat-Reader']==backend
     if change=='insert':assert 'data-riwayat-id="900001"' in after.text
     else:
      row=re.search('<tr class="rh-item" data-riwayat-id="1980".*?</tr>',after.text,re.S)[0]
      assert 'Batal' in row
     outputs.append((C.canonical(r),C.canonical(after)))
     results.append(dict(change=change,backend=backend,during_fetch=C.canonical(r),next_request=C.canonical(after),ids=re.findall(r'data-riwayat-id="(\d+)"',after.text)))
    finally:
     if lock.is_in_transaction():await lock.execute('ROLLBACK')
     if not task.done():task.cancel()
     await asyncio.gather(task,return_exceptions=True)
     if change=='insert':await writer.execute('DELETE FROM timbangan_transaksi WHERE id=900001')
     elif 'old' in locals():await writer.execute('UPDATE timbangan_transaksi SET status_transaksi=$1 WHERE id=1980',old)
   assert outputs[0]==outputs[1],(change,'Different concurrent statement semantics')
  await writer.execute('DROP VIEW suppliers');await writer.execute('ALTER TABLE rust_fixture_suppliers RENAME TO suppliers');await writer.execute('DROP FUNCTION rust_fixture_barrier(text)')
  assert before==await C.snapshot()
  (C.ROOT/'evidence'/f'{C.tenant}-concurrent.json').write_text(json.dumps(dict(cases=results,isolation='READ COMMITTED, commit during page SELECT retains statement snapshot; next request fresh; count/list is not atomic',business_unchanged=True),indent=2))
  print('Concurrent insert/cancel native ↔ Rust 4 PASS',flush=True)
 finally:
  if await writer.fetchval("SELECT to_regclass('rust_fixture_suppliers') IS NOT NULL"):
   await writer.execute('DROP VIEW IF EXISTS suppliers');await writer.execute('ALTER TABLE rust_fixture_suppliers RENAME TO suppliers');await writer.execute('DROP FUNCTION IF EXISTS rust_fixture_barrier(text)')
  await writer.close();await lock.close();await observer.close();await C.close(pairs)
asyncio.run(main())
