import asyncio,os,json,base64,hmac,hashlib,time
import common_antrean as C
from sqlalchemy import select,text,update
from app.timbangan.models import TimbanganTransaksi
from hmu_identitas import token
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 actor,c=pairs[0];other=C.fixture['tenants']['tf_b' if C.tenant=='tf_a' else 'tf_a'];denials=0
 try:
  os.environ['TERAFLOW_RUST_ANTREAN']='1'
  baseline=await c.get(C.API);assert baseline.headers['x-teraflow-antrean-reader']=='laravel-rust'
  for extra,age in [(dict(company_id=other['company'],ruang_id=other['room']),60),(dict(company_id=C.cfg['company'],ruang_id=C.cfg['room']),-5)]:
   cookie=token.buat_token(C.security._kunci(),akun_id=actor.id,versi=actor.token_version,umur_detik=age,ekstra=extra)
   async with C.httpx.AsyncClient(transport=C.httpx.ASGITransport(app=C.app),base_url='http://uji',cookies={C.security.NAMA_COOKIE:cookie}) as stranger:
    r=await stranger.get(C.API);assert r.status_code in (401,403) and 'baris' not in r.json();denials+=1
  scope=(await c.get('/timbangan/api/v1/antrean/konteks')).json()['scope']
  assert (await c.get(C.API,headers={'X-TeraFlow-Scope':'foreign'})).status_code==409
  assert (await c.get(C.API,headers={'X-TeraFlow-Scope':scope})).status_code==200
  proof=dict(company_id=C.cfg['company'],ruang_id=C.cfg['room'],actor=actor.id,role=actor.role,exp=int(time.time())+2,path=C.API,contract=1,params=dict(halaman=1,ukuran=20))
  def headers(p):
   enc=base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=');sig=base64.urlsafe_b64encode(hmac.new(C.reader._KUNCI,enc.encode(),hashlib.sha256).digest()).decode().rstrip('=')
   return {'x-riwayat-proof':enc,'x-riwayat-signature':sig}
  private='/api/v1/antrean/partai'
  assert (await C.reader._KLIEN.get(private)).status_code==403
  for patch in [dict(company_id=other['company']),dict(ruang_id=other['room']),dict(actor=0),dict(role='TAMU'),dict(exp=int(time.time())-5),dict(exp=int(time.time())+30),dict(path='/timbangan/transaksi'),dict(contract=2),dict(extra='x')]:
   assert (await C.reader._KLIEN.get(private,headers=headers({**proof,**patch}))).status_code==403;denials+=1
  assert (await c.get(private)).status_code==404
  # Wrong database binding is rejected by its marker, then canonical local fallback.
  from dataclasses import replace
  from app import config
  original_config=config.settings
  await C.reader.tutup()
  try:
   config.settings=replace(original_config,database_url=other['url']);await C.reader.mulai();proof['exp']=int(time.time())+2
   assert (await C.reader._KLIEN.get(private,headers=headers(proof))).status_code==503
   r=await c.get(C.API);assert r.headers['x-teraflow-antrean-reader']=='native' and r.json()==baseline.json()
  finally:await C.reader.tutup();config.settings=original_config;await C.reader.mulai()
  # Unsupported integration is a whole-result fallback, never an omitted row.
  async with C.Session() as db:original=dict((await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.id==5))).mappings().one())
  for patch in [dict(pengiriman_snapshot={'versi':1,'pelanggan_nama':'Pelanggan terikat '+C.tenant}),dict(lintasan_transfer={'versi':1}),dict(arah='KELUAR')]:
   async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**patch));await db.commit()
   try:
    r=await c.get(C.API);assert r.headers['x-teraflow-antrean-reader']=='native' and r.json()['total']==baseline.json()['total']
   finally:
    async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**original));await db.commit()
  # Invalid/timeout transport, source drift, process death all keep canonical DTO.
  original_client=C.reader._KLIEN
  for handler in [lambda r:C.httpx.Response(200,json={'total':True}),lambda r:C.httpx.Response(503,json={})]:
   C.reader._KLIEN=C.httpx.AsyncClient(transport=C.httpx.MockTransport(handler),base_url='http://uji')
   try:
    r=await c.get(C.API);assert r.headers['x-teraflow-antrean-reader']=='native' and r.json()==baseline.json()
   finally:await C.reader._KLIEN.aclose();C.reader._KLIEN=original_client
  # No snapshot cache survives a committed correction/status change.
  async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(timbang1_kg=9.876));await db.commit()
  try:
   os.environ['TERAFLOW_RUST_ANTREAN']='0';a=(await c.get(C.API)).json();os.environ['TERAFLOW_RUST_ANTREAN']='1';b=(await c.get(C.API)).json();assert a==b and any(row['berat_kg']=='9.876' for row in b['baris'])
  finally:
   async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**original));await db.commit()
  async def fetch(i):
   r=await pairs[i%len(pairs)][1].get(C.API);assert r.status_code==200 and r.headers['x-teraflow-antrean-reader']=='laravel-rust'
  await asyncio.gather(*(fetch(i) for i in range(8)))
  async with C.Session() as db:
   rows=(await db.execute(text("SELECT state,count(*) FROM pg_stat_activity WHERE application_name='teraflow-riwayat-laravel-rust' AND datname=current_database() GROUP BY state"))).all();assert sum(n for _,n in rows)<=2 and all(state!='idle in transaction' for state,_ in rows)
  C.reader._PROSES.kill();await C.reader._PROSES.wait();assert (await c.get(C.API)).headers['x-teraflow-antrean-reader']=='native'
  await C.reader.tutup();await C.reader.mulai();assert (await c.get(C.API)).headers['x-teraflow-antrean-reader']=='laravel-rust'
  assert before==await C.snapshot()
  C.receipt(C.tenant+'-antrean-boundaries.json',dict(denials=denials,pool=[list(r) for r in rows],whole_native_fallback=True,next_request_fresh=True,recovery=True,business_unchanged=True))
 finally:await C.close(pairs)
asyncio.run(main())
