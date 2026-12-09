import asyncio,base64,json,time,hmac,hashlib
import common_detail as C
from sqlalchemy import text
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 ids=json.loads((C.ROOT/'evidence'/f'{C.tenant}-pemeriksaan-seed.json').read_text())['ids'];c=pairs[0][1]
 path='/api/v3/detail';proof=dict(company_id=C.cfg['company'],ruang_id=C.cfg['room'],actor=pairs[0][0].id,role=pairs[0][0].role,exp=int(time.time())+2,path=C.API,contract=1,params={'id':ids['closed']})
 def headers(p,sign=True):
  e=base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=');s=base64.urlsafe_b64encode(hmac.new(C.reader._KUNCI,e.encode(),hashlib.sha256).digest()).decode().rstrip('=')
  return {'x-riwayat-proof':e,'x-riwayat-signature':s if sign else 'wrong'}
 try:
  # Use canonical claims, not a fabricated business session. Private fixture
  # proof variants below are negative tests against the actual signed reader.
  from hmu_identitas.ruang_data import KUNCI
  assert (await C.reader._KLIEN.get(path)).status_code==403
  for change in ({'company_id':99999},{'ruang_id':'wrong'},{'path':'/wrong'},{'exp':int(time.time())-5},{'role':'viewer'},{'actor':0}):
   r=await C.reader._KLIEN.get(path,headers=headers({**proof,**change}));assert r.status_code in (403,422),r.status_code
  assert (await C.reader._KLIEN.get(path,headers=headers(proof,False))).status_code==403
  assert (await C.reader._KLIEN.get(path,headers=headers({**proof,'path':'/timbangan/api/v1/detail'}))).status_code==403
  assert (await C.reader._KLIEN.get(path,headers=headers({**proof,'path':'/timbangan/api/v2/detail'}))).status_code==403
  # Gateway always validates a fresh real synthetic login before Rust.
  C.security.NAMA_COOKIE
  token=c.cookies.get(C.security.NAMA_COOKIE);c.cookies.clear();assert (await c.get(C.API,params={'id':ids['closed']})).status_code==401;c.cookies.set(C.security.NAMA_COOKIE,token)
  async with C.Session() as db:
   original=await db.scalar(text('SELECT status FROM timbangan_akun WHERE id=:id'),dict(id=pairs[0][0].id))
   await db.execute(text("UPDATE timbangan_akun SET status='nonaktif' WHERE id=:id"),dict(id=pairs[0][0].id));await db.commit()
  try:assert (await c.get(C.API,params={'id':ids['closed']})).status_code==401
  finally:
   async with C.Session() as db:await db.execute(text('UPDATE timbangan_akun SET status=:s WHERE id=:id'),dict(s=original,id=pairs[0][0].id));await db.commit()
  assert (await c.get(C.API,params={'id':ids['closed']})).headers['x-teraflow-detail-reader']=='laravel-rust'
  # A real PostgreSQL timeout releases the same two-connection Rust pool.
  async with C.Session() as lock:
   tx=await lock.begin();await lock.execute(text('LOCK TABLE timbangan_penimbangan IN ACCESS EXCLUSIVE MODE'))
   try:
    proof['exp']=int(time.time())+2;start=time.monotonic()
    r=await C.reader._KLIEN.get(path,headers=headers(proof));elapsed=time.monotonic()-start
    assert r.status_code==503 and elapsed<2.8,(r.status_code,elapsed)
   finally:await tx.rollback()
  assert (await c.get(C.API,params={'id':ids['closed']})).headers['x-teraflow-detail-reader']=='laravel-rust'
  # Expired/cross-company browser sessions cannot acquire a private read proof.
  from hmu_identitas import token as tokens
  other=C.fixture['tenants']['tf_b' if C.tenant=='tf_a' else 'tf_a']
  for claims,age in [({'company_id':other['company'],'ruang_id':other['room']},60),({'company_id':C.cfg['company'],'ruang_id':C.cfg['room']},-5)]:
   cookie=tokens.buat_token(C.security._kunci(),akun_id=pairs[0][0].id,versi=pairs[0][0].token_version,umur_detik=age,ekstra=claims)
   async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies={C.security.NAMA_COOKIE:cookie}) as stranger:
    r=await stranger.get(C.API,params={'id':ids['closed']});assert r.status_code in (401,403) and 'ticket' not in r.json()
  await asyncio.gather(*(c.get(C.API,params={'id':ids['closed']}) for _ in range(6)))
  async with C.Session() as db:
   pool=(await db.execute(text("SELECT state,count(*) FROM pg_stat_activity WHERE application_name='teraflow-riwayat-laravel-rust' AND datname=current_database() GROUP BY state"))).all()
   assert sum(n for _,n in pool)<=2 and all(s!='idle in transaction' for s,_ in pool)
  C.reader._PROSES.kill();await C.reader._PROSES.wait()
  assert (await c.get(C.API,params={'id':ids['closed']})).headers['x-teraflow-detail-reader']=='native'
  await C.reader.tutup();await C.reader.mulai()
  assert (await c.get(C.API,params={'id':ids['closed']})).headers['x-teraflow-detail-reader']=='laravel-rust'
  assert before==await C.snapshot()
  C.receipt(C.tenant+'-pemeriksaan-boundaries.json',dict(unsigned=1,invalid_proof=8,anonymous=1,revoked=1,recovered=1,statement_timeout_seconds=elapsed,pool=[list(r) for r in pool],cross_tenant_expiry=2,business_unchanged=True))
 finally:await C.close(pairs)
asyncio.run(main())
