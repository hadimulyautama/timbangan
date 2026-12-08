import asyncio,os,time,statistics,psutil
import common_master as C
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 account,c=next((a,c) for a,c in pairs if a.role=='PETUGAS');await c.get('/timbangan/masuk');results={};np=psutil.Process();rp=psutil.Process(C.reader._PROSES.pid)
 def cpu(p):t=p.cpu_times();return t.user+t.system
 try:
  for path in C.PATHS:
   results[path]={}
   for flag in ('0','1'):
    os.environ['TERAFLOW_RUST_MASTER']=flag
    for _ in range(3):assert (await c.get(path)).status_code==200
   for concurrency in (1,4):
    times={k:[] for k in ('native','laravel-rust')};sql={k:[] for k in times};cp={k:[] for k in times};mem={k:[] for k in times};expected=None
    for block in range(10):
     for flag,label in ([('0','native'),('1','laravel-rust')] if block%2==0 else [('1','laravel-rust'),('0','native')]):
      os.environ['TERAFLOW_RUST_MASTER']=flag;sem=asyncio.Semaphore(concurrency)
      async def one():
       nonlocal expected
       async with sem:
        t=time.perf_counter();r=await c.get(path);dt=(time.perf_counter()-t)*1000
        assert r.status_code==200 and r.headers['x-teraflow-master-reader']==label
        canonical=C.canonical(r)
        if expected is None:expected=canonical
        assert canonical==expected,(path,'content changed')
        times[label].append(dt)
      a,b=cpu(np),cpu(rp);C.queries.clear();await asyncio.gather(*(one() for _ in range(10)))
      sql[label].append(len(C.queries)/10);cp[label].append(((cpu(np)-a)*100,(cpu(rp)-b)*100));mem[label].append((np.memory_info().rss,rp.memory_info().rss))
    results[path][str(concurrency)]={}
    for label,values in times.items():
     v=sorted(values);results[path][str(concurrency)][label]=dict(n=len(v),p50_ms=v[49],p95_ms=v[94],p99_ms=v[98],max_ms=v[-1],native_sql_per_request=statistics.mean(sql[label]),native_cpu_ms=statistics.mean(x[0] for x in cp[label]),rust_cpu_ms=statistics.mean(x[1] for x in cp[label]),native_rss_max=max(x[0] for x in mem[label]),rust_rss_max=max(x[1] for x in mem[label]))
  async with C.Session() as db:pool=await db.scalar(C.text("SELECT count(*) FROM pg_stat_activity WHERE application_name='teraflow-riwayat-laravel-rust' AND datname=current_database()"));assert pool<=2
  assert before==await C.snapshot()
  C.receipt(C.tenant+'-master-benchmark.json',dict(results=results,gets=2000,transport='native full GET ASGI, PETUGAS, no TCP/TLS',warmup_per_variant=3,order='crossed paired blocks',pool_observed=pool,pool_max=2,business_unchanged=True,limits='n100 per variant/concurrency/path, p99 descriptive. Native SQL counter excludes Rust. Rust source: scope marker SELECT, shared advisory lock SELECT, single catalog SELECT plus transaction SET/timezone controls. No live PG SQL/I/O/CPU instrumentation. Existing Rust child remains resident in both variants, process snapshots not image RAM comparison. Synthetic master20+ and2000 tickets; not production SLO.'))
  print('Master five screens 2000 paired GET PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
