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
  for patch in [dict(pengiriman_snapshot={'versi':1,'pelanggan':'Pelanggan terikat '+C.tenant,'muatan':[{'pelanggan_id':1,'pelanggan':'Pelanggan terikat '+C.tenant,'berat_kg':'2.000'}]}),dict(arah='TRANSFER',lintasan_transfer={'versi':1,'asal':{'gudang_id':1,'nama':'Gudang Lama'},'tujuan':{'pilihan':'silo:1','gudang_id':2,'silo_id':1,'nama':'Silo Tersimpan'}}),dict(arah='KELUAR')]:
   async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**patch));await db.commit()
   try:
    r=await c.get(C.API);assert r.headers['x-teraflow-antrean-reader']=='native' and r.json()['total']==baseline.json()['total']
   finally:
    async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**original));await db.commit()
  # A real synthetic live shipping context is searched through the canonical
  # Native reader, including its customer/order matches outside ticket columns.
  async with C.Session() as db:
   kid=await db.scalar(text('INSERT INTO kiriman_keluar(timbangan_transaksi_id) VALUES(5) RETURNING id'))
   customer=await db.scalar(text('SELECT min(id) FROM pelanggan'));user=await db.scalar(text('SELECT min(id) FROM users'))
   oid=await db.scalar(text("INSERT INTO outgoing_records(kode,tanggal,waktu,input_by,pelanggan_id,kiriman_id,status,nama_pembeli) VALUES('OUT-ANTREAN-UJI',CURRENT_DATE,CURRENT_TIMESTAMP,:u,:p,:k,'dimuat',:n) RETURNING id"),dict(u=user,p=customer,k=kid,n='PEMILIK-ANTREAN-'+C.tenant))
   await db.execute(text("INSERT INTO outgoing_items(outgoing_record_id,item_type,berat_kg) VALUES(:o,'byproduct_curah',10.25),(:o,'byproduct_curah',20.50)"),dict(o=oid))
   await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(arah='KELUAR'));await db.commit()
  try:
   r=await c.get(C.API,params={'q':'PEMILIK-ANTREAN-'+C.tenant});assert r.headers['x-teraflow-antrean-reader']=='native'
   data=r.json();assert data['total']==1 and data['baris'][0]['id']==5 and data['baris'][0]['pihak']=='Pengiriman · 1 pelanggan · 2 baris barang'
  finally:
   async with C.Session() as db:
    await db.execute(text('DELETE FROM outgoing_items WHERE outgoing_record_id=:o'),dict(o=oid))
    await db.execute(text('DELETE FROM outgoing_records WHERE id=:o'),dict(o=oid))
    await db.execute(text('DELETE FROM kiriman_keluar WHERE id=:k'),dict(k=kid))
    await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**original));await db.commit()
  # Empty active queue is a real PostgreSQL case, not an unavailable result.
  async with C.Session() as db:
   saved=[dict(x) for x in (await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.cara_timbang=='PARTAI'))).mappings()]
   await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.cara_timbang=='PARTAI').values(status_tiket='SELESAI'));await db.commit()
  try:
   empty=[]
   for flag in ('0','1'):
    os.environ['TERAFLOW_RUST_ANTREAN']=flag;r=await c.get(C.API+'?halaman=100');assert r.status_code==200
    assert r.headers['x-teraflow-antrean-reader']==('native' if flag=='0' else 'laravel-rust')
    data=r.json();assert data['total']==data['partai']==0 and data['baris']==[] and data['halaman']==1;empty.append(data)
   assert empty[0]==empty[1]
  finally:
   async with C.Session() as db:
    for row in saved:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==row['id']).values(**row))
    await db.commit()
   os.environ['TERAFLOW_RUST_ANTREAN']='1'
  # Invalid/timeout transport, source drift, process death all keep canonical DTO.
  original_client=C.reader._KLIEN
  for handler in [lambda r:C.httpx.Response(200,json={'total':True}),lambda r:C.httpx.Response(503,json={})]:
   C.reader._KLIEN=C.httpx.AsyncClient(transport=C.httpx.MockTransport(handler),base_url='http://uji')
   try:
    r=await c.get(C.API);assert r.headers['x-teraflow-antrean-reader']=='native' and r.json()==baseline.json()
   finally:await C.reader._KLIEN.aclose();C.reader._KLIEN=original_client
  # No snapshot cache survives a committed stored-field/status change.
  async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(timbang1_kg=9.876));await db.commit()
  try:
   os.environ['TERAFLOW_RUST_ANTREAN']='0';a=(await c.get(C.API)).json();os.environ['TERAFLOW_RUST_ANTREAN']='1';b=(await c.get(C.API)).json();assert a==b and any(row['berat_kg']=='9.876' for row in b['baris'])
  finally:
   async with C.Session() as db:await db.execute(update(TimbanganTransaksi).where(TimbanganTransaksi.id==5).values(**original));await db.commit()
  # The new Laravel transaction must release its connection after a real
  # PostgreSQL statement timeout, not only a mocked HTTP503 or process exit.
  async with C.Session() as locker:
   locked=await locker.begin();await locker.execute(text('LOCK TABLE timbangan_penimbangan IN ACCESS EXCLUSIVE MODE'))
   try:
    proof['exp']=int(time.time())+2;started=time.monotonic()
    response=await C.reader._KLIEN.get(private,headers=headers(proof));timeout_seconds=time.monotonic()-started
    assert response.status_code==503 and timeout_seconds<2.8,('statement timeout budget',response.status_code,timeout_seconds)
   finally:await locked.rollback()
  recovered=await c.get(C.API);assert recovered.headers['x-teraflow-antrean-reader']=='laravel-rust' and recovered.json()==baseline.json()
  async def fetch(i):
   r=await pairs[i%len(pairs)][1].get(C.API);assert r.status_code==200 and r.headers['x-teraflow-antrean-reader']=='laravel-rust'
  await asyncio.gather(*(fetch(i) for i in range(8)))
  async with C.Session() as db:
   rows=(await db.execute(text("SELECT state,count(*) FROM pg_stat_activity WHERE application_name='teraflow-riwayat-laravel-rust' AND datname=current_database() GROUP BY state"))).all();assert sum(n for _,n in rows)<=2 and all(state!='idle in transaction' for state,_ in rows)
  C.reader._PROSES.kill();await C.reader._PROSES.wait();assert (await c.get(C.API)).headers['x-teraflow-antrean-reader']=='native'
  await C.reader.tutup();await C.reader.mulai();assert (await c.get(C.API)).headers['x-teraflow-antrean-reader']=='laravel-rust'
  assert before==await C.snapshot()
  C.receipt(C.tenant+'-antrean-boundaries.json',dict(denials=denials,pool=[list(r) for r in rows],whole_native_fallback=True,next_request_fresh=True,recovery=True,statement_timeout_seconds=timeout_seconds,business_unchanged=True))
 finally:await C.close(pairs)
asyncio.run(main())
