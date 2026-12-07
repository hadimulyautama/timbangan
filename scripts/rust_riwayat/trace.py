"""Separate untimed SQL trace; no logging overhead in latency samples."""
import asyncio,json,os
import common as C
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();out=[]
 os.environ.update(RUST_LOG='warn,sqlx::query=debug',LOG_FORMAT='json',LOG_CHANNEL='stderr')
 log=C.ROOT/'evidence/laravel-rust-sql.jsonl';stream=log.open('w');original=asyncio.create_subprocess_exec
 async def child(*args,**kwargs):return await original(*args,**kwargs,stdout=stream,stderr=stream)
 asyncio.create_subprocess_exec=child
 try:await C.reader.mulai()
 finally:asyncio.create_subprocess_exec=original
 try:
  assert C.reader._PROSES
  for path in ('/timbangan/transaksi?per_halaman=20','/timbangan/transaksi?per_halaman=20&status=NORMAL','/timbangan/transaksi?per_halaman=20&cari=TIDAK-ADA'):
   os.environ['TERAFLOW_RUST_RIWAYAT']='1';await pairs[0][1].get(path)
   start=log.stat().st_size;n=len(C.queries)
   r=await pairs[0][1].get(path);assert r.headers['X-TeraFlow-Riwayat-Reader']=='laravel-rust'
   rust_python=C.queries[n:];await asyncio.sleep(.01)
   with log.open('rb') as file:file.seek(start);chunk=file.read().decode()
   lines=[]
   for line in chunk.splitlines():
    try:entry=json.loads(line)
    except ValueError:continue
    if entry.get('target')=='sqlx::query':lines.append(entry)
   assert lines,'SQLx query trace missing; do not guess count'
   os.environ['TERAFLOW_RUST_RIWAYAT']='0';n=len(C.queries);native=await pairs[0][1].get(path);assert C.canonical(native)==C.canonical(r)
   out.append(dict(path=path,native_sqlalchemy_events=C.queries[n:],rust_parent_sqlalchemy_events=rust_python,rust_sqlx_events=lines,native_isolation_probe_not_in_sqlalchemy_events=True))
  assert before==await C.snapshot()
  (C.ROOT/'evidence/sql-trace.json').write_text(json.dumps(dict(requests=out,timed=False,business_unchanged=True),indent=2))
 finally:await C.close(pairs);stream.close()
asyncio.run(main())
