"""Equal-payload JSON A/B on owned PostgreSQL; never a production SLO claim."""
import json,math,os,resource,time,statistics,sys
from datetime import timedelta
from pathlib import Path
import asyncpg
from sqlalchemy import event,text
from app.timbangan.db import hari_ini
from app.timbangan import logic,riwayat_rust

def percentile(xs,q):return sorted(xs)[math.ceil(len(xs)*q)-1]
async def run(client,engine,root):
    url=os.environ['DATABASE_URL'];assert '@127.0.0.1:' in url and '/uji_rekap_' in url
    con=await asyncpg.connect(url.replace('postgresql+asyncpg://','postgresql://'))
    current=[];capture=[];results={};sqls={}
    def executed(conn,cursor,statement,parameters,ctx,many):
        if capture:current.append(statement)
        if statement.startswith('SELECT count(timbangan_transaksi.id) AS jumlah'):sqls['native']=(statement,parameters)
    event.listen(engine.sync_engine,'before_cursor_execute',executed)
    try:
        for days in (31,365):
            params={'dari':str(hari_ini()-timedelta(days=days-1)),'sampai':str(hari_ini())}
            samples={'native':[],'rust':[]};blocks=[];expected=None
            for n,variant in enumerate(['native','rust','rust','native']):
                os.environ['TERAFLOW_RUST_REKAP']='0' if variant=='native' else '1'
                # Startup and warmup are not included in request timings.
                for _ in range(3):assert (await client.get('/timbangan/api/v1/rekap',params=params)).status_code==200
                label=f'{days}-{n}-{variant}'
                await con.execute('SELECT 1 /* rekap-measure-BEGIN-'+label+' */')
                cpu0=resource.getrusage(resource.RUSAGE_SELF);block_start=time.perf_counter()
                for sample in range(50):
                    await con.execute('SELECT 1 /* rekap-sample-BEGIN-'+label+'-'+str(sample)+' */')
                    current.clear();capture.append(True);start=time.perf_counter()
                    try:r=await client.get('/timbangan/api/v1/rekap',params=params)
                    finally:capture.clear()
                    elapsed=(time.perf_counter()-start)*1000
                    await con.execute('SELECT 1 /* rekap-sample-END-'+label+'-'+str(sample)+' */')
                    assert r.status_code==200 and r.headers['x-teraflow-rekap-reader']==('native' if variant=='native' else 'laravel-rust')
                    body=r.json()
                    if expected is None:expected=body
                    assert body==expected,'Payload changed between variants'
                    samples[variant].append({'sample_key':label+'-'+str(sample),'ms':elapsed,'native_orm_statements':len(current),'bytes':len(r.content)})
                cpu1=resource.getrusage(resource.RUSAGE_SELF)
                await con.execute('SELECT 1 /* rekap-measure-END-'+label+' */')
                blocks.append({'label':label,'variant':variant,'n':50,'wall_seconds':time.perf_counter()-block_start,'gateway_cpu_seconds':cpu1.ru_utime+cpu1.ru_stime-cpu0.ru_utime-cpu0.ru_stime,'gateway_peak_rss_bytes':cpu1.ru_maxrss*(1 if sys.platform=='darwin' else 1024)})
            result={'days':days,'samples_per_variant':100,'order':['native','rust','rust','native'],'warmup_per_block':3,'concurrency':1,'equal_payload':True,'blocks':blocks,'results':{},'raw':samples}
            for variant,rows in samples.items():
                xs=[r['ms'] for r in rows];result['results'][variant]={'p50_ms':statistics.median(xs),'p95_ms':percentile(xs,.95),'p99_ms':percentile(xs,.99),'min_ms':min(xs),'max_ms':max(xs),'native_orm_statement_counts':sorted({r['native_orm_statements'] for r in rows}),'response_bytes':sorted({r['bytes'] for r in rows})}
            sql=Path(__file__).resolve().parents[2]/'backend/src/persistence/dao/rekap.sql'
            rust_plan=await con.fetchval('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+sql.read_text(),params['dari'],params['sampai'],json.dumps(sorted(logic.STATUS_WAJIB_PERIKSA)))
            statement,args=sqls['native'];native_plan=await con.fetchval('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+statement,*args)
            result['plans']={'rust':json.loads(rust_plan),'native':json.loads(native_plan)}
            results[str(days)]=result
        report={'fixture':'canonical two-application PostgreSQL18.6, company41, small 63-ticket synthetic dataset','marker_connection_pid':con.get_server_pid(),'variants':'Same GET /timbangan/api/v1/rekap payload and authentication, Native versus Laravel Rust aggregate','results':results,'limitations':['Small synthetic correctness workload; not archive-size or production capacity proof.','Native ORM counts omit private Rust statements; total SQL separately parsed from owned PostgreSQL log between block markers.','Gateway CPU/RSS only; live Rust CPU, physical I/O and representative concurrent production load not measured.','Host is shared; these are local diagnostic timings, not an exclusive-host capacity benchmark.'],'production':False}
        (root/'measure.json').write_text(json.dumps(report,indent=2))
    finally:
        event.remove(engine.sync_engine,'before_cursor_execute',executed);await con.close();os.environ['TERAFLOW_RUST_REKAP']='1'
