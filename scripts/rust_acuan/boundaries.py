"""Actual auth, transaction scope, malformed payload, lock timeout and recovery."""
import asyncio,os,json,time,base64,hmac,hashlib
import common as C
from sqlalchemy import text
from hmu_identitas import token
from hmu_identitas.ruang_data import klaim_sesi

def sign(proof):
 value=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
 return {'x-riwayat-proof':value,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(C.reader._KUNCI,value.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();checks=[];a,c=pairs[0];await C.reader.mulai();assert C.reader._PROSES
 path='/timbangan/acuan'
 try:
  for name,age,claims in [('expired_cookie',-60,klaim_sesi()),('wrong_room',60,{**klaim_sesi(),'ruang_id':C.fixture['tenants']['tf_b']['room']})]:
   bad=token.buat_token(C.security._kunci(),akun_id=a.id,versi=1,umur_detik=age,ekstra=claims)
   async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies={C.security.NAMA_COOKIE:bad}) as guest:assert (await guest.get(path)).status_code in (303,401)
   checks.append(name)
  peer=C.fixture['tenants']['tf_b'];foreign=token.buat_token(token.kunci_dari(peer['secret']),akun_id=a.id,versi=1,umur_detik=60,ekstra=dict(company_id=peer['company'],ruang_id=peer['room']))
  async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies={C.security.NAMA_COOKIE:foreign}) as guest:assert (await guest.get(path)).status_code in (303,401)
  checks.append('foreign_cookie_colliding_account_id')
  async with C.Session() as db:
   old=dict((await db.execute(text('SELECT token_version,updated_at FROM timbangan_akun WHERE id=:i'),dict(i=a.id))).mappings().one());await db.execute(text('UPDATE timbangan_akun SET token_version=token_version+1 WHERE id=:i'),dict(i=a.id));await db.commit()
  try:assert (await c.get(path)).status_code in (303,401);checks.append('native_revocation')
  finally:
   async with C.Session() as db:await db.execute(text('UPDATE timbangan_akun SET token_version=:v,updated_at=:at WHERE id=:i'),dict(v=old['token_version'],at=old['updated_at'],i=a.id));await db.commit()
  async with C.Session() as db:
   await db.execute(text('SELECT 1'));assert await C.reader.baca_acuan(db,a) is None
  checks.append('active_transaction_native')
  from sqlalchemy.ext.asyncio import async_sessionmaker
  async with async_sessionmaker(C.engine.execution_options(isolation_level='REPEATABLE READ'),expire_on_commit=False)() as db:assert await C.reader.baca_acuan(db,a) is None
  checks.append('repeatable_read_native')
  real=C.reader._KLIEN
  class Broken:
   def __init__(self,data):self.data=data
   async def get(self,*args,**kwargs):return C.httpx.Response(200,json=self.data)
  try:
   for bad in ({},[],[{'judul':'Pemasok','isi':[]}]*4,[{'judul':t,'isi':[1]} for t in ('Pemasok','Pelanggan','Jenis barang','Kendaraan')]):
    C.reader._KLIEN=Broken(bad)
    async with C.Session() as db:assert await C.reader.baca_acuan(db,a) is None
    checks.append('bad_payload_native')
  finally:C.reader._KLIEN=real
  # A miswired connection may not cross the immutable company/room guard.
  from app import config
  from dataclasses import replace
  original=config.settings;await C.reader.tutup()
  proof=dict(company_id=C.cfg['company'],ruang_id=C.cfg['room'],actor=a.id,role=a.role,path=path,contract=1,params=None,exp=int(time.time())+2)
  try:
   config.settings=replace(original,database_url=peer['url']);await C.reader.mulai();proof['exp']=int(time.time())+2
   assert (await C.reader._KLIEN.get('/api/v1/acuan',headers=sign(proof))).status_code==503;checks.append('wrong_database_denied')
  finally:await C.reader.tutup();config.settings=original;await C.reader.mulai()
  # Unknown master falls back to the complete native result, not an empty list.
  key='jenis_hasil_samping:bad-acuan-fixture'
  async with C.Session() as db:await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),dict(k=key,v='not json'));await db.commit()
  try:
   os.environ['TERAFLOW_RUST_ACUAN']='0';native=(await c.get(path)).json()['daftar'];os.environ['TERAFLOW_RUST_ACUAN']='1';r=await c.get(path)
   assert r.json()['daftar']==native and r.headers['x-teraflow-acuan-reader']=='native';checks.append('master_parse_native')
  finally:
   async with C.Session() as db:await db.execute(text('DELETE FROM setelan_pabrik WHERE kunci=:k'),dict(k=key));await db.commit()
  import asyncpg
  locker=await asyncpg.connect(C.cfg['url'].replace('postgresql+asyncpg://','postgresql://'))
  try:
   await locker.execute('BEGIN');await locker.execute('SELECT pg_advisory_xact_lock(861274003)');proof['exp']=int(time.time())+2
   started=time.monotonic();r=await C.reader._KLIEN.get('/api/v1/acuan',headers=sign(proof));assert r.status_code==503 and time.monotonic()-started<3.5;checks.append('lock_timeout_bounded')
  finally:await locker.execute('ROLLBACK');await locker.close()
  assert (await c.get(path)).headers['x-teraflow-acuan-reader']=='laravel-rust';checks.append('timeout_recovered')
  C.reader._PROSES.kill();await C.reader._PROSES.wait();assert (await c.get(path)).headers['x-teraflow-acuan-reader']=='native';await C.reader.tutup();await C.reader.mulai();assert (await c.get(path)).headers['x-teraflow-acuan-reader']=='laravel-rust';checks.append('worker_restarted')
  assert before==await C.snapshot();(C.ROOT/'evidence/acuan-boundaries.json').write_text(json.dumps(dict(checks=checks,business_unchanged=True),indent=2));print('Acuan boundaries',len(checks),'PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
