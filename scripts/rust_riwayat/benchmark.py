"""Paired full native HTTP/ASGI entry, not a live-production/network benchmark."""
import asyncio,hashlib,json,math,os,resource,subprocess,time
import common as C
from sqlalchemy import text,event

def quantile(values,q):return sorted(values)[max(0,math.ceil(len(values)*q)-1)]
def proc(pid):
 try:
  row=open(f'/proc/{pid}/stat').read().split();return dict(cpu_seconds=(int(row[13])+int(row[14]))/os.sysconf('SC_CLK_TCK'),rss_bytes=int(row[23])*os.sysconf('SC_PAGE_SIZE'))
 except (OSError,IndexError):return None

async def main():
 C.protect();pairs=await C.clients();results=[]
 async with C.Session() as db:
  count=await db.scalar(text('SELECT count(*) FROM timbangan_transaksi'));assert count==2003,'Benchmark seed already extended; inspect receipt'
  # Bounded INSERT SELECT batches, native typed columns, no business writer.
  for start in range(2004,100004,5000):
   await db.execute(text("""INSERT INTO timbangan_transaksi SELECT (jsonb_populate_record(NULL::timbangan_transaksi,to_jsonb(t)||jsonb_build_object('id',g.i,'kode','RUST-SCALE-'||g.i,'kunci_kiriman',NULL,'tanggal',CURRENT_DATE-(g.i%30)::integer,'status_kontrol',CASE WHEN g.i%3=0 THEN 'NORMAL' ELSE 'PERLU_PEMERIKSAAN' END))).* FROM timbangan_transaksi t CROSS JOIN generate_series(CAST(:a AS integer),CAST(:b AS integer)) g(i) WHERE t.id=1"""),dict(a=start,b=min(start+4999,100003)))
   await db.commit()
  await db.execute(text('ANALYZE timbangan_transaksi'));await db.commit()
 before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 paths=['/timbangan/transaksi?per_halaman=20','/timbangan/transaksi?per_halaman=20&status=NORMAL','/timbangan/transaksi?per_halaman=20&cari=Pemasok']
 sql_ms=[]
 def before_sql(conn,cursor,statement,*args):conn.info['rust_bench_start']=time.perf_counter()
 def after_sql(conn,cursor,statement,*args):sql_ms.append((time.perf_counter()-conn.info.pop('rust_bench_start'))*1000)
 event.listen(C.engine.sync_engine,'before_cursor_execute',before_sql);event.listen(C.engine.sync_engine,'after_cursor_execute',after_sql)
 try:
  for path in paths:
   os.environ['TERAFLOW_RUST_RIWAYAT']='0';native=await pairs[0][1].get(path)
   os.environ['TERAFLOW_RUST_RIWAYAT']='1';rust=await pairs[0][1].get(path)
   assert C.canonical(native)==C.canonical(rust) and rust.headers['X-TeraFlow-Riwayat-Reader']=='laravel-rust'
   for concurrency in (1,2,4):
    samples={x:[] for x in ('native','laravel-rust')};counts={x:[] for x in samples};durations={x:[] for x in samples};cpu_before=proc(C.reader._PROSES.pid);native_before=resource.getrusage(resource.RUSAGE_SELF)
    async def request(backend):
     start=time.perf_counter();r=await pairs[0][1].get(path);ms=(time.perf_counter()-start)*1000
     assert r.status_code==200 and r.headers['X-TeraFlow-Riwayat-Reader']==backend and C.canonical(r)==C.canonical(native)
     return ms
    # Cross order, 25 samples per block = 100 per variant; warmups excluded.
    for block,backend in enumerate(('native','laravel-rust','laravel-rust','native','laravel-rust','native','native','laravel-rust')):
     os.environ['TERAFLOW_RUST_RIWAYAT']='1' if backend=='laravel-rust' else '0'
     await request(backend);nq=len(C.queries);nt=len(sql_ms)
     for start in range(0,25,concurrency):samples[backend].extend(await asyncio.gather(*(request(backend) for _ in range(min(concurrency,25-start)))))
     counts[backend].append((len(C.queries)-nq)/25);durations[backend].append(sum(sql_ms[nt:])/25)
    cpu_after=proc(C.reader._PROSES.pid);native_after=resource.getrusage(resource.RUSAGE_SELF)
    async with C.Session() as db:
     pools=list((await db.execute(text("SELECT application_name,state,count(*) n FROM pg_stat_activity WHERE datname=current_database() GROUP BY application_name,state ORDER BY application_name,state"))).mappings())
    assert sum(r['n'] for r in pools if r['application_name']=='teraflow-riwayat-laravel-rust')<=2
    for backend,values in samples.items():
     results.append(dict(path=path,concurrency=concurrency,backend=backend,n=len(values),p50_ms=quantile(values,.5),p95_ms=quantile(values,.95),p99_ms=quantile(values,.99),samples_ms=values,python_sql_per_request=counts[backend],python_execute_ms_per_request=durations[backend],pool_snapshot=[dict(r) for r in pools],rust_cpu_before=cpu_before,rust_cpu_after=cpu_after,python_cpu_delta=native_after.ru_utime+native_after.ru_stime-native_before.ru_utime-native_before.ru_stime))
    print(path,concurrency,[(b,round(quantile(v,.95),2)) for b,v in samples.items()],flush=True)
  assert before==await C.snapshot(),'Benchmark GET changed business data'
  report=dict(rows=100003,entry='native GET via ASGITransport, no TCP/TLS',n_per_variant_scenario=100,results=results,binary_sha256=hashlib.sha256(C.BINARY.read_bytes()).hexdigest(),business_unchanged=True,limits=['Synthetic, not production','p99 is descriptive from 100 samples','Python SQL timing includes driver execution; Rust SQL/fetch not split in timed blocks','CPU spans both variants per scenario; RSS/pool are snapshots, not peak','No exclusive physical-machine claim'])
  (C.ROOT/'evidence/benchmark.json').write_text(json.dumps(report,indent=2))
 finally:
  event.remove(C.engine.sync_engine,'before_cursor_execute',before_sql);event.remove(C.engine.sync_engine,'after_cursor_execute',after_sql);await C.close(pairs)
asyncio.run(main())
