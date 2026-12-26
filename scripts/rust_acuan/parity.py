import asyncio,os,json,time,base64,hmac,hashlib
import common as C
from jsonschema import Draft202012Validator
SPEC=json.loads((C.SOURCE/"contracts/openapi/riwayat-internal-v1.json").read_text())
CONTRACT=Draft202012Validator(SPEC["components"]["schemas"]["Acuan"])
from sqlalchemy import text
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 path='/timbangan/acuan';report=[]
 assert (await C.reader._KLIEN.get('/api/v1/acuan/readiness')).status_code==403
 ready=(await C.reader._KLIEN.get('/api/readiness')).json()
 probe=await C.reader._KLIEN.get('/api/v1/acuan/readiness',headers={'x-reader-instance':ready['instance']});assert probe.json()['read_only'] is True
 try:
  for a,c in pairs:
   answers=[]
   for flag in ('0','1'):
    os.environ['TERAFLOW_RUST_ACUAN']=flag;r=await c.get(path);assert r.status_code==200,r.text
    assert r.headers['x-teraflow-acuan-reader']==('native' if flag=='0' else 'laravel-rust')
    assert set(r.json())=={'pukul','daftar'};answers.append(r.json()['daftar'])
   assert answers[0]==answers[1]
   CONTRACT.validate(answers[1])
   assert any('nonaktif ikut acuan' in x for x in answers[1][1]['isi']);assert 'RAHASIA' not in json.dumps(answers[1])
   # Shared proof and pool must leave existing Riwayat active and identical.
   html=[]
   for flag in ('0','1'):
    os.environ['TERAFLOW_RUST_RIWAYAT']=flag;r=await c.get('/timbangan/transaksi?per_halaman=20');assert r.status_code==200
    html.append(C.canonical(r))
   assert html[0]==html[1]
   report.append(dict(role=a.role,acuan_equal=True,history_equal=True))
  c=pairs[0][1];os.environ['TERAFLOW_RUST_RIWAYAT']='1'
  async with C.Session() as db:await db.execute(text("UPDATE pelanggan SET nama_pelanggan=:n WHERE id=1"),dict(n='Fresh '+C.tenant));await db.commit()
  assert 'Fresh '+C.tenant in (await c.get(path)).json()['daftar'][1]['isi']
  async with C.Session() as db:await db.execute(text("UPDATE pelanggan SET nama_pelanggan=:n WHERE id=1"),dict(n='Pelanggan '+C.tenant));await db.commit()
  expected=(await c.get(path)).json()['daftar']
  # Simultaneous reads share the existing max-two pool.
  responses=await asyncio.gather(*(c.get(path if i%2==0 else '/timbangan/transaksi') for i in range(8)));assert all(r.status_code==200 for r in responses)
  async with C.Session() as db:assert await db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND application_name='teraflow-riwayat-laravel-rust'"))<=2
  proof={**C.cfg,'company_id':C.cfg['company'],'ruang_id':C.cfg['room'],'actor':1,'role':pairs[0][0].role,'exp':int(time.time())+2,'path':path,'contract':1,'params':None}
  proof={k:proof[k] for k in ('company_id','ruang_id','actor','role','exp','path','contract','params')}
  for change in [dict(company_id=999),dict(ruang_id='other'),dict(exp=int(time.time())-5),dict(role='GUEST'),dict(path='/timbangan/transaksi'),dict(extra=1)]:
   q={**proof,**change};e=base64.urlsafe_b64encode(json.dumps(q).encode()).decode().rstrip('=');sig=base64.urlsafe_b64encode(hmac.new(C.reader._KUNCI,e.encode(),hashlib.sha256).digest()).decode().rstrip('=')
   assert (await C.reader._KLIEN.get('/api/v1/acuan',headers={'x-riwayat-proof':e,'x-riwayat-signature':sig})).status_code==403
  C.reader._PROSES.kill();await C.reader._PROSES.wait();r=await c.get(path);assert r.json()['daftar']==expected and r.headers['x-teraflow-acuan-reader']=='native'
  async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji') as guest:assert (await guest.get(path)).status_code in (303,401)
  assert before==await C.snapshot()
  (C.ROOT/'evidence'/(C.tenant+'-acuan-parity.json')).write_text(json.dumps(dict(roles=report,scope_denials=6,pool_limit=2,business_unchanged=True),indent=2))
  print(C.tenant,'Acuan and Riwayat parity PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
