import asyncio,os,json,base64,hmac,hashlib,time
import common_master as C
from dataclasses import asdict
from sqlalchemy import select,text,insert
from app.timbangan.models import TimbanganJenis,TimbanganAkun
from hmu_identitas import token
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 admin,c=pairs[0];path='/timbangan/pilih/MASUK';denials=0
 try:
  os.environ['TERAFLOW_RUST_MASTER']='1'
  r=await c.get(path);assert r.status_code==200 and r.headers['x-teraflow-master-reader']=='laravel-rust'
  for cookies in ({},{C.security.NAMA_COOKIE:'invalid'}):
   async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies=cookies) as guest:
    x=await guest.get(path);assert x.status_code in (303,401);denials+=1
  other=C.fixture['tenants']['tf_b' if C.tenant=='tf_a' else 'tf_a']
  for extra,age in [(dict(company_id=other['company'],ruang_id=other['room']),60),(dict(company_id=C.cfg['company'],ruang_id=C.cfg['room']),-5)]:
   cookie=token.buat_token(C.security._kunci(),akun_id=admin.id,versi=admin.token_version,umur_detik=age,ekstra=extra)
   async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies={C.security.NAMA_COOKIE:cookie}) as guest:
    assert (await guest.get(path)).status_code in (303,401);denials+=1
  async with C.Session() as db:
   version=await db.scalar(select(TimbanganAkun.token_version).where(TimbanganAkun.id==admin.id))
   await db.execute(text('UPDATE timbangan_akun SET token_version=token_version+1 WHERE id=:i'),dict(i=admin.id));await db.commit()
  assert (await c.get(path)).status_code in (303,401)
  async with C.Session() as db:await db.execute(text('UPDATE timbangan_akun SET token_version=:v WHERE id=:i'),dict(i=admin.id,v=version));await db.commit()
  proof={'company_id':C.cfg['company'],'ruang_id':C.cfg['room'],'actor':admin.id,'role':admin.role,'exp':int(time.time())+2,'path':C.module.PATH,'contract':1,'params':{'dasar':{k:asdict(C.module.logic.JENIS_PETA[k]) for k in ('BROKEN','BROKEN_MASUK','MENIR','BEKATUL','REJECT')}}}
  def headers(p):
   enc=base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=');sig=base64.urlsafe_b64encode(hmac.new(C.reader._KUNCI,enc.encode(),hashlib.sha256).digest()).decode().rstrip('=')
   return {'x-riwayat-proof':enc,'x-riwayat-signature':sig}
  private='/api/v1/master-penimbangan'
  assert (await C.reader._KLIEN.get(private)).status_code==403;denials+=1
  for patch in [dict(company_id=other['company']),dict(ruang_id=other['room']),dict(actor=0),dict(role='TAMU'),dict(exp=int(time.time())-10),dict(exp=int(time.time())+100),dict(path='/timbangan/acuan'),dict(contract=2),dict(extra='x')]:
   assert (await C.reader._KLIEN.get(private,headers=headers({**proof,**patch}))).status_code==403;denials+=1
  assert (await c.get(private)).status_code==404
  expected=(await c.get(path));pid=C.reader._PROSES.pid
  original=C.reader._KLIEN;C.reader._KLIEN=C.httpx.AsyncClient(transport=C.httpx.MockTransport(lambda r:C.httpx.Response(200,json={'contract':True})),base_url='http://uji')
  try:
   r=await c.get(path);assert r.headers['x-teraflow-master-reader']=='native' and C.canonical(r)==C.canonical(expected)
  finally:await C.reader._KLIEN.aclose();C.reader._KLIEN=original
  # Same session cannot carry read projection across dirty/explicit transactions.
  async with C.Session() as db:
   async with db.begin():assert await C.module.baca(db,admin) is None
   db.add(TimbanganJenis(kode='NEVER_SAVED',nama='Tidak disimpan'))
   assert await C.module.baca(db,admin) is None;await db.rollback()
  # Source/local changes must be visible on next read; restore exact timestamps.
  async with C.Session() as db:old=dict((await db.execute(select(TimbanganJenis.__table__).where(TimbanganJenis.kode=='GABAH_KERING'))).mappings().one())
  async with C.Session() as db:
   await db.execute(text("UPDATE timbangan_jenis SET nama=:n,tara_bawaan_kg=.7777 WHERE kode='GABAH_KERING'"),dict(n='Nama baru '+C.tenant));await db.commit()
  async with C.Session() as db:
   result=await C.module.baca(db,admin);assert result is not None and result.aturan('GABAH_KERING').nama=='Nama baru '+C.tenant and result.tara['GABAH_KERING']==.7777
   await db.execute(TimbanganJenis.__table__.update().where(TimbanganJenis.id==old['id']).values(**old));await db.commit()
  async with C.Session() as db:
   all_rows=[dict(row) for row in (await db.execute(select(TimbanganJenis.__table__))).mappings()]
   await db.execute(TimbanganJenis.__table__.delete());await db.commit()
  try:
   r=await c.get(path);assert r.status_code==200 and r.headers['x-teraflow-master-reader']=='native'
  finally:
   async with C.Session() as db:await db.execute(insert(TimbanganJenis),all_rows);await db.commit()
  # A miswired shared reader may not serve metadata from the other company.
  from app import config
  from dataclasses import replace
  original_config=config.settings
  await C.reader.tutup()
  try:
   config.settings=replace(original_config,database_url=other['url']);await C.reader.mulai()
   proof['exp']=int(time.time())+2
   assert (await C.reader._KLIEN.get(private,headers=headers(proof))).status_code==503
   assert (await c.get(path)).headers['x-teraflow-master-reader']=='native'
  finally:
   await C.reader.tutup();config.settings=original_config;await C.reader.mulai()
  pid=C.reader._PROSES.pid
  # Master lock and one SELECT snapshot make both metadata sources coherent.
  async with C.Session() as db:
   lock=await db.begin();await db.execute(text('SELECT pg_advisory_xact_lock(861274003)'))
   task=asyncio.create_task(c.get(path));await asyncio.sleep(.1);assert not task.done()
   await lock.rollback()
   assert (await task).headers['x-teraflow-master-reader']=='laravel-rust'
  # A slow master lock is bounded in the private reader; pool recovers.
  async with C.Session() as locker:
   lock=await locker.begin();await locker.execute(text('SELECT pg_advisory_xact_lock(861274003)'))
   proof['exp']=int(time.time())+2;started=time.monotonic()
   response=await C.reader._KLIEN.get(private,headers=headers(proof))
   assert response.status_code==503 and time.monotonic()-started<3.5
   await lock.rollback()
  assert (await c.get(path)).headers['x-teraflow-master-reader']=='laravel-rust'
  async def concurrent(i):
   account,client=pairs[i%len(pairs)];r=await client.get(path);assert r.status_code==200 and r.headers['x-teraflow-master-reader']=='laravel-rust'
  await asyncio.gather(*(concurrent(i) for i in range(6)))
  assert C.reader._PROSES.pid==pid
  async with C.Session() as db:pool=await db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE application_name='teraflow-riwayat-laravel-rust' AND datname=current_database()"));assert pool<=2
  C.reader._PROSES.kill();await C.reader._PROSES.wait()
  assert (await c.get(path)).headers['x-teraflow-master-reader']=='native'
  await C.reader.tutup();await C.reader.mulai();assert (await c.get(path)).headers['x-teraflow-master-reader']=='laravel-rust'
  # Previously released readers stay active in the shared child.
  assert (await c.get('/timbangan/acuan')).headers['x-teraflow-acuan-reader']=='laravel-rust'
  assert (await c.get('/timbangan/transaksi')).headers['x-teraflow-riwayat-reader']=='laravel-rust'
  assert before==await C.snapshot(),'Boundary checks changed persisted data'
  C.receipt(C.tenant+'-master-boundaries.json',dict(denials=denials,revocation=True,empty_native_fallback=True,malformed_native_fallback=True,dirty_transaction_native=True,master_freshness=True,shared_lock=True,lock_timeout_recovered=True,wrong_database_denied=True,concurrent=6,shared_child=True,pool_observed=pool,worker_restart=True,previous_readers=True,business_unchanged=True))
  print(C.tenant,'master isolation/freshness/fallback PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
