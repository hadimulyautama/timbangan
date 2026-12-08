"""Untimed trace: separates gateway events and real Rust SQL/EXPLAIN."""
import asyncio,json,os,re
import asyncpg
import common_antrean as C
from sqlalchemy import text
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();out=[]
 os.environ.update(RUST_LOG='warn,sqlx::query=debug',LOG_FORMAT='json',LOG_CHANNEL='stderr')
 path=C.ROOT/'evidence/antrean-sql.jsonl';stream=path.open('w');original=asyncio.create_subprocess_exec
 async def child(*args,**kwargs):return await original(*args,**kwargs,stdout=stream,stderr=stream)
 asyncio.create_subprocess_exec=child
 try:await C.reader.mulai()
 finally:asyncio.create_subprocess_exec=original
 try:
  for page in (1,4):
   requests=[]
   for flag in ('0','1'):
    os.environ['TERAFLOW_RUST_ANTREAN']=flag
    await pairs[0][1].get(C.API);start=path.stat().st_size;n=len(C.queries)
    r=await pairs[0][1].get(C.API+f'?halaman={page}');assert r.status_code==200
    events=C.queries[n:];await asyncio.sleep(.02);raw=path.read_bytes()[start:].decode();rust=[]
    for line in raw.splitlines():
     try:j=json.loads(line)
     except ValueError:continue
     if j.get('target')=='sqlx::query':rust.append(j)
    if flag=='1':assert rust,'No real Rust SQL trace; do not guess'
    requests.append(dict(flag=flag,python_sql=events,rust_sql=rust))
   out.append(dict(page=page,requests=requests))
  # Explain only the exact checked-in new DAO SELECTs on this owned fixture.
  sqls=re.findall(r'r#"(.*?)"#', (C.SOURCE/'rust-reader/src/antrean/persistence/dao.rs').read_text(),re.S)
  conn=await asyncpg.connect(C.cfg['url'].replace('postgresql+asyncpg://','postgresql://'))
  try:
   plans=[]
   for sql in sqls:
    assert sql.lstrip().startswith('SELECT')
    args=[20,0] if '$1' in sql else []
    plans.append(json.loads(await conn.fetchval('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '+sql,*args)))
  finally:await conn.close()
  assert before==await C.snapshot();C.receipt('antrean-trace.json',dict(cases=out,plans=plans,timed=False,business_unchanged=True))
 finally:await C.close(pairs);stream.close()
asyncio.run(main())
