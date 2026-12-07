"""Real native auth, full-page fallback/freshness and bounded private reader."""
import asyncio,os,json,time,copy,base64,hmac,hashlib
from datetime import date,timedelta
import common as C
from sqlalchemy import text
from app.timbangan import service
from hmu_identitas import token
from hmu_identitas.ruang_data import klaim_sesi

def sign(proof):
 value=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
 return {'x-riwayat-proof':value,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(C.reader._KUNCI,value.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
async def request(c,url,backend=None):
 r=await c.get(url);assert r.status_code==200,(url,r.status_code)
 if backend:assert r.headers['X-TeraFlow-Riwayat-Reader']==backend,(url,'backend mismatch')
 return r
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();checks=[];a,c=pairs[0];await C.reader.mulai();assert C.reader._PROSES
 path='/timbangan/transaksi?per_halaman=20'
 try:
  for tail in ('&cari=UJB-000004','&cari=UJB-000005','&cari=UJB-000007','&per_halaman=99999','&hal=-12',"&cari=%27OR%201%3D1--",'&jenis=hs_0123456789abcde','&dari=9999-01-01&sampai=9999-12-30'):
   os.environ['TERAFLOW_RUST_RIWAYAT']='0';native=await request(c,path+tail)
   os.environ['TERAFLOW_RUST_RIWAYAT']='1';rust=await request(c,path+tail,'laravel-rust');assert C.canonical(native)==C.canonical(rust);checks.append('parity:'+tail)
  os.environ['TERAFLOW_RUST_RIWAYAT']='0';native=await request(c,path)
  os.environ['TERAFLOW_RUST_RIWAYAT']='1';rust=await request(c,path,'laravel-rust');assert C.canonical(native)==C.canonical(rust)
  assert 'Pengiriman · 1 pelanggan · 2 baris barang' in (await request(c,path+'&cari=UJB-000004')).text;checks.append('live_shipping_summary')
  f=service.FilterTransaksi(dari=date.today()-timedelta(days=13),sampai=date.today(),sertakan_void=True)
  async with C.Session() as db:
   await db.execute(text('UPDATE timbangan_transaksi SET status_transaksi=status_transaksi WHERE false'))
   assert await C.reader.baca(db,a,f,1,20) is None;checks.append('written_or_active_transaction_falls_back')
  for field,value in [('sertakan_void',False),('petugas_id',1),('supplier_id',1),('nomor_polisi','W 123 UJ')]:
   original=getattr(f,field);setattr(f,field,value)
   async with C.Session() as db:assert await C.reader.baca(db,a,f,1,20) is None
   setattr(f,field,original);checks.append('unsupported_scope:'+field)
  special=C.Session.kw['bind'].execution_options(isolation_level='REPEATABLE READ')
  from sqlalchemy.ext.asyncio import async_sessionmaker
  async with async_sessionmaker(special,expire_on_commit=False)() as db:
   assert await C.reader.baca(db,a,f,1,20) is None;checks.append('repeatable_read_falls_back')
  # Native session is checked before a Rust request is made.
  for name,age,claims in [('expired_cookie',-60,klaim_sesi()),('wrong_room',60,{**klaim_sesi(),'ruang_id':C.fixture['tenants']['tf_b']['room']})]:
   bad=token.buat_token(C.security._kunci(),akun_id=a.id,versi=1,umur_detik=age,ekstra=claims)
   async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies={C.security.NAMA_COOKIE:bad}) as guest:
    denied=await guest.get(path);assert denied.status_code in (303,401);checks.append(name)
  async with C.Session() as db:
   old=dict((await db.execute(text('SELECT token_version,updated_at FROM timbangan_akun WHERE id=:i'),dict(i=a.id))).mappings().one())
   await db.execute(text('UPDATE timbangan_akun SET token_version=token_version+1 WHERE id=:i'),dict(i=a.id));await db.commit()
  try:
   assert (await c.get(path)).status_code in (303,401);checks.append('native_revocation')
  finally:
   async with C.Session() as db:
    await db.execute(text('UPDATE timbangan_akun SET token_version=:v,updated_at=:at WHERE id=:i'),dict(v=old['token_version'],at=old['updated_at'],i=a.id));await db.commit()
  proof=dict(company_id=C.cfg['company'],ruang_id=C.cfg['room'],actor=a.id,role=a.role,path='/timbangan/transaksi',contract=1,params=dict(dari=(date.today()-timedelta(days=13)).isoformat(),sampai=date.today().isoformat(),arah=[],jenis=None,status=None,tiket=None,cari=None,halaman=1,ukuran=20),exp=int(time.time())+2)
  for name,change,expected in [('expired_proof',{'exp':0},403),('company',{'company_id':32},403),('room',{'ruang_id':'other'},403),('role',{'role':'customer'},403),('path',{'path':'/timbangan/acuan'},403),('extra_sql',{'sql':'DELETE FROM users'},403),('size',{'params':{**proof['params'],'ukuran':100000}},400)]:
   p=copy.deepcopy(proof);p['exp']=int(time.time())+2;p.update(change);r=await C.reader._KLIEN.get('/api/riwayat',headers=sign(p));assert r.status_code==expected,(name,r.status_code);checks.append(name)
  assert (await C.reader._KLIEN.get('/api/riwayat')).status_code==403;checks.append('missing_proof')
  # Cross-wired DSN must fail even with a valid proof for this deployment.
  # The room metadata is immutable; do not disable its DB guard to test it.
  from app import config
  from dataclasses import replace
  original_settings=config.settings
  await C.reader.tutup()
  try:
   config.settings=replace(original_settings,database_url=C.fixture['tenants']['tf_b']['url']);await C.reader.mulai()
   proof['exp']=int(time.time())+2
   assert (await C.reader._KLIEN.get('/api/riwayat',headers=sign(proof))).status_code==503
   checks.append('database_room_independently_checked')
  finally:
   await C.reader.tutup();config.settings=original_settings;await C.reader.mulai()
  peer=C.fixture['tenants']['tf_b'];foreign=token.buat_token(token.kunci_dari(peer['secret']),akun_id=a.id,versi=1,umur_detik=60,ekstra=dict(company_id=peer['company'],ruang_id=peer['room']))
  async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies={C.security.NAMA_COOKIE:foreign}) as guest:
   denied=await guest.get(path);assert denied.status_code in (303,401) and 'Pelanggan tf_a' not in denied.text;checks.append('foreign_tenant_cookie_colliding_account_id')
  proof['exp']=int(time.time())+2;raw=(await C.reader._KLIEN.get('/api/riwayat',headers=sign(proof))).json()
  for name,damage in [('missing_column',lambda x:x['baris'][0]['trx'].pop('kode')),('duplicate_id',lambda x:x['baris'].__setitem__(1,copy.deepcopy(x['baris'][0]))),('foreign_check',lambda x:x['pemeriksaan'].append(dict(transaksi_id=999999,status='SELESAI'))),('negative_total',lambda x:x.update(total=-1))]:
   damaged=copy.deepcopy(raw);damage(damaged)
   try:C.reader._halaman(damaged,1,20)
   except (ValueError,KeyError,TypeError):pass
   else:raise AssertionError('Malformed reader payload accepted: '+name)
   checks.append('reject_payload:'+name)
  # Unknown master JSON uses the canonical reader, rather than omitting data.
  async with C.Session() as db:
   await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai) VALUES('jenis_hasil_samping:bad-rust-fixture','not json')"));await db.commit()
  try:
   os.environ['TERAFLOW_RUST_RIWAYAT']='0';n=await request(c,path)
   os.environ['TERAFLOW_RUST_RIWAYAT']='1';r=await request(c,path,'native');assert C.canonical(n)==C.canonical(r);checks.append('malformed_master_native_fallback')
  finally:
   async with C.Session() as db:await db.execute(text("DELETE FROM setelan_pabrik WHERE kunci='jenis_hasil_samping:bad-rust-fixture'"));await db.commit()
  key='jenis_hasil_samping:broken'
  async with C.Session() as db:original=await db.scalar(text('SELECT nilai FROM setelan_pabrik WHERE kunci=:k'),dict(k=key))
  try:
   row=json.loads(original);row['nama']='Nama setelah commit'
   async with C.Session() as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),dict(k=key,v=json.dumps(row)));await db.commit()
   r=await request(c,path,'laravel-rust');assert 'Nama setelah commit' in r.text
   os.environ['TERAFLOW_RUST_RIWAYAT']='0';n=await request(c,path);assert C.canonical(n)==C.canonical(r);os.environ['TERAFLOW_RUST_RIWAYAT']='1';checks.append('master_read_after_commit')
  finally:
   async with C.Session() as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),dict(k=key,v=original));await db.commit()
  # A dead worker never turns an error into an empty page.
  C.reader._PROSES.kill();await C.reader._PROSES.wait();fallback=await request(c,path,'native');assert C.canonical(fallback)==C.canonical(native);checks.append('worker_dead_native_fallback')
  await C.reader.tutup();await C.reader.mulai();assert (await request(c,path,'laravel-rust')).status_code==200;checks.append('worker_restart_recovery')
  for tail in ('&dari=0001-01-01&sampai=9999-12-31','&hal=100000000000000000000000000000'):
   os.environ['TERAFLOW_RUST_RIWAYAT']='0';n=await request(c,path+tail)
   os.environ['TERAFLOW_RUST_RIWAYAT']='1';r=await request(c,path+tail,'native');assert C.canonical(n)==C.canonical(r);checks.append('unsupported_native:'+tail)
  # Real query timeout/pool saturation, not a mocked network failure.
  import asyncpg
  locker=await asyncpg.connect(C.cfg['url'].replace('postgresql+asyncpg://','postgresql://'))
  try:
   await locker.execute('BEGIN');await locker.execute('SELECT pg_advisory_xact_lock(861274003)')
   proof['exp']=int(time.time())+2
   started=time.monotonic()
   responses=await asyncio.gather(*(C.reader._KLIEN.get('/api/riwayat',headers=sign(proof)) for _ in range(3)))
   assert all(r.status_code==503 for r in responses) and time.monotonic()-started<3.5
   checks.append('real_timeout_and_pool_saturation_bounded')
  finally:
   await locker.execute('ROLLBACK');await locker.close()
  assert (await request(c,path,'laravel-rust')).status_code==200
  raw=await asyncpg.connect(C.cfg['url'].replace('postgresql+asyncpg://','postgresql://'))
  try:
   sessions=await raw.fetch("SELECT state,count(*) n FROM pg_stat_activity WHERE application_name='teraflow-riwayat-laravel-rust' AND datname=current_database() GROUP BY state")
   assert sum(r['n'] for r in sessions)<=2 and not any(r['state']=='idle in transaction' for r in sessions)
   checks.append('pool_released_after_timeout')
  finally:await raw.close()
  await C.reader.tutup()
  os.environ.pop('TERAFLOW_RUST_PORT',None);await C.reader.mulai();assert (await request(c,path,'laravel-rust')).status_code==200;checks.append('per_worker_ephemeral_port')
  assert before==await C.snapshot(),'Fixture business/identity fingerprint changed'
  report=dict(tenant=C.tenant,total=len(checks),checks=checks,business_unchanged=True);(C.ROOT/'evidence'/f'{C.tenant}-boundaries.json').write_text(json.dumps(report,indent=2));print('Boundary checks',len(checks),'PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
