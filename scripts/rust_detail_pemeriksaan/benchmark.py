"""Paired same JSON contract and rows, not old 40-card HTML vs new 20 rows."""
import asyncio,os,time,math,statistics,resource,json
import common_detail as C
import psutil
from sqlalchemy import text

def pct(values,p):return sorted(values)[max(0,math.ceil(len(values)*p)-1)]
def summary(values):return dict(n=len(values),p50=round(pct(values,.5),3),p95=round(pct(values,.95),3),p99=round(pct(values,.99),3))
async def main():
 ids=json.loads((C.ROOT/'evidence'/f'{C.tenant}-pemeriksaan-seed.json').read_text())['ids'];target=ids['closed']
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 report=[]
 try:
  for concurrency in (1,2):
   readings={f:[] for f in ('0','1')};sql={f:[] for f in ('0','1')};cpu={f:0 for f in ('0','1')};child_cpu={f:0 for f in ('0','1')};rss=[];hashes={};pool=[];child=psutil.Process(C.reader._PROSES.pid)
   for flag in ('0','1','1','0'):
    os.environ['TERAFLOW_RUST_DETAIL']=flag
    for _ in range(3):assert (await pairs[0][1].get(C.API,params={'id':target})).status_code==200
    started_cpu=time.process_time();t0=sum(child.cpu_times()[:2]);sem=asyncio.Semaphore(concurrency)
    async def one(i):
     async with sem:
      path=C.API+'?id='+str(target);q0=len(C.queries);t=time.perf_counter();r=await pairs[0][1].get(path);elapsed=(time.perf_counter()-t)*1000
      assert r.status_code==200 and r.headers['x-teraflow-detail-reader']==('native' if flag=='0' else 'laravel-rust')
      key=i%4;payload=r.json();raw=json.dumps(payload,sort_keys=True);old=hashes.setdefault(key,raw);assert raw==old
      readings[flag].append(elapsed)
      if concurrency==1:sql[flag].append(len(C.queries)-q0)
    await asyncio.gather(*(one(i) for i in range(50)))
    cpu[flag]+=time.process_time()-started_cpu;child_cpu[flag]+=sum(child.cpu_times()[:2])-t0;rss.append(dict(flag=flag,gateway=psutil.Process().memory_info().rss,rust=child.memory_info().rss))
    async with C.Session() as db:pool.append(await db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE application_name='teraflow-riwayat-laravel-rust' AND datname=current_database()")))
   report.append(dict(concurrency=concurrency,native=summary(readings['0']),rust=summary(readings['1']),gateway_sql_per_request={f:summary(sql[f]) if sql[f] else 'not separable under concurrent instrumentation' for f in sql},gateway_cpu_seconds=cpu,rust_cpu_seconds=child_cpu,rss_bytes_end_of_block=rss,rust_pool_connections=pool))
  assert before==await C.snapshot()
  C.receipt('pemeriksaan-benchmark.json',dict(results=report,business_unchanged=True,limits='Small synthetic PostgreSQL fixture, same complete single-ticket detail API contract. Gateway SQL count excludes private Rust SQL; total Rust statement count not measured. An untimed selected-query PostgreSQL plan is captured separately. Not production or million-row capacity. 100 samples per variant/concurrency; p99 near maximum is descriptive, not a production SLO. CPU seconds are separated for gateway and Rust child; RSS is sampled at block end, not a continuous peak.'))
 finally:await C.close(pairs)
asyncio.run(main())
