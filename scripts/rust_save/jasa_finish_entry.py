"""Delta only: queued Jasa finish and old queued form sent after same-tab cutover."""
import os,sys,asyncio,json,hashlib,base64,hmac,socket,uuid
from datetime import timedelta
from pathlib import Path
import httpx
from sqlalchemy import text,select,func
import entry as B
ROOT,OUT,C=B.ROOT,B.OUT,B.C
Session,engine,rr=B.Session,B.engine,B.rr
T,K=B.TimbanganTransaksi,B.TimbanganKiriman
results=[]
def record(case,**e):results.append(dict(case=case,**e))
async def seed():
 await B.seed()
 from app.models import Pelanggan
 async with Session()as db:
  for i in [1,2]:db.add(Pelanggan(id=i,nama_pelanggan='Pemilik sintetis '+str(i),kledo_contact_id=600+i))
  await db.commit()
async def ticket(customer=1):
 async with Session()as db:
  a=await db.get(B.TimbanganAkun,101)
  t=await B.service.simpan_timbang_pertama(db,akun=a,data=B.service.InputTimbang(kunci=str(uuid.uuid4()),arah='MASUK',jenis_kode='GABAH_KERING',berat_kg=15000,jasa=True,pelanggan_id=customer,nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis',muatan=[B.service.InputMuatan(jenis_kode='GABAH_KERING',jumlah_karung=200,tara_per_karung_kg=.25,berat_acuan_kg=9900)]))
  t.timbang1_waktu-=timedelta(minutes=10);await db.commit();return t.id
async def owner(id,customer):
 async with Session()as db:
  t=await db.get(T,id);assert t.jasa is True and t.pelanggan_id==customer and t.supplier_id is None and t.jasa_id is None
 snap=await B.snapshot(id);assert snap['process']['jenis_pemilik']=='pelanggan'and snap['process']['id_pemilik']==customer;return snap
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  for customer,opts in [(1,{}),(2,{'berat_acuan_kg':'11000'}),(1,{'jumlah_karung':'201','tara_per_karung_kg':'0.12345','berat_acuan_kg':'9940.1235'}),(2,{'berat_kg':'5000.0005'}),(1,{'pelanggan_id':'2','supplier_id':'1','jasa':'false'})]:
   left,right=await ticket(customer),await ticket(customer);a,b=await B.payload(c,left,**opts),await B.payload(c,right,**opts)
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_JASA']='0';x=await B.post(c,left,a);assert x.status_code==200,x.text
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_JASA']='1';y=await B.post(c,right,b);assert y.status_code==200 and y.headers.get('x-teraflow-second-writer')=='laravel-rust',(y.status_code,y.text)
   native,rust=await owner(left,customer),await owner(right,customer);assert native==rust,(opts,native,rust)
   assert rust['status_tiket']=='SELESAI'and rust['audits'].count('SIMPAN_TIMBANG_2')==1 and rust['timbang1_kg']=='15000.0'
   record('native-rust-jasa-finish-parity',customer=customer,input=opts,exact_snapshot_equal=True,checks=rust['checks'],owner_preserved=True)
  for opts in [{'jumlah_karung':'0'},{'berat_kg':'16000'}]:
   id=await ticket();p=await B.payload(c,id,**opts);before=await B.snapshot(id)
   r=await B.post(c,id,p);assert r.status_code==422 and await B.snapshot(id)==before,r.text
   async with Session()as db:assert await db.get(K,p['kunci'])is None
   record('invalid-final-values',input=opts,http=422,no_write=True)
  id=await ticket();p=await B.payload(c,id,berat_acuan_kg='11000');replies=await asyncio.gather(*(B.post(c,id,p)for _ in range(4)))
  assert all(r.status_code==200 and r.json()==replies[0].json()for r in replies),[(r.status_code,r.text)for r in replies]
  snap=await owner(id,1);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1 and snap['checks']==1
  assert (await B.post(c,id,{**p,'berat_kg':'5010'})).status_code==409 and await B.snapshot(id)==snap
  os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_JASA']='0';r=await B.post(c,id,p);assert r.status_code==200 and r.json()==replies[0].json() and await B.snapshot(id)==snap
  os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_JASA']='1'
  f=ROOT/'tools'/f'jasa-finish-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=replies[0].json())))
  try:
   child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/jasa_finish_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release69-reader')});assert await child.wait()==0
  finally:f.unlink(missing_ok=True)
  assert await B.snapshot(id)==snap
  record('parallel-retry-conflict-flag-exact69',parallel=4,one_audit=True,one_inspection=True,receipt_equal=True,schema_retained=True)
  id=await ticket();p=await B.payload(c,id,berat_acuan_kg='11000');original=rr._KLIEN.post
  async def lost(*a,**kw):
   r=await original(*a,**kw);assert r.status_code==200,r.text
   raise httpx.ReadTimeout('synthetic committed acknowledgement lost')
  rr._KLIEN.post=lost
  try:r=await B.post(c,id,p);assert r.status_code==503,r.text
  finally:rr._KLIEN.post=original
  snap=await owner(id,1);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1 and snap['checks']==1
  assert (await B.post(c,id,p)).status_code==200 and await B.snapshot(id)==snap
  record('commit-ack-lost',initial_http=503,retry_http=200,one_audit=True,one_inspection=True)
  id=await ticket();a,b=await B.payload(c,id),await B.payload(c,id,berat_kg='5010');replies=await asyncio.gather(B.post(c,id,a),B.post(c,id,b));codes=sorted(r.status_code for r in replies)
  assert codes in ([200,409],[200,422]),[(r.status_code,r.text)for r in replies]
  assert (await owner(id,1))['audits'].count('SIMPAN_TIMBANG_2')==1
  record('two-keys-one-ticket',statuses=codes,one_audit=True)
  for change in ["pelanggan_id=2","status_transaksi='VOID'"]:
   id=await ticket();p=await B.payload(c,id);original=rr._KLIEN.post
   async def stale(*args,**kw):
    async with Session()as db:await db.execute(text('UPDATE timbangan_transaksi SET '+change+',updated_at=now() WHERE id=:id'),{'id':id});await db.commit()
    return await original(*args,**kw)
   rr._KLIEN.post=stale
   try:r=await B.post(c,id,p);assert r.status_code==409,r.text
   finally:rr._KLIEN.post=original
   async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None and await db.get(K,p['kunci'])is None
   record('owner-status-stale',change=change,http=409,no_partial_write=True)
  id=await ticket();p=await B.payload(c,id,berat_acuan_kg='11000');before=await B.snapshot(id)
  async with Session()as db:
   code=await db.scalar(text('SELECT kode FROM timbangan_transaksi WHERE id=:id'),{'id':id})
   await db.execute(text("CREATE FUNCTION fixture_fail_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.entitas_id='"+code+"' AND NEW.aksi='SIMPAN_TIMBANG_2' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_audit()'));await db.commit()
  r=await B.post(c,id,p);assert r.status_code==503 and await B.snapshot(id)==before,r.text
  async with Session()as db:
   assert await db.get(K,p['kunci'])is None
   await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_audit()'));await db.commit()
  assert (await B.post(c,id,p)).status_code==200
  record('failure-after-update-atomic-rollback',same_key_retry=True)
  id=await ticket();p=await B.payload(c,id);original=rr._KLIEN.post
  async def forbidden(*a,**kw):raise AssertionError('plain Jasa finish must stay Native')
  rr._KLIEN.post=forbidden
  try:r=await c.post(f'/timbangan/tiket/{id}',data=p);assert r.status_code==303,r.text
  finally:rr._KLIEN.post=original
  assert (await owner(id,1))['audits'].count('SIMPAN_TIMBANG_2')==1
  record('plain-jasa-finish-native-before-dispatch',http=303)
  binary=os.environ['TERAFLOW_RUST_BIN'];await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release69-reader')
  try:
   await rr.mulai();assert not rr._KEMAMPUAN.get('second_jasa_save_v1')
   id=await ticket();p=await B.payload(c,id);r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')is None,r.text
   id=await ticket();p=await B.payload(c,id,aksi='sementara');r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')=='laravel-rust',r.text
  finally:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
  record('actual69-sidecar-new-source',finish_native_before_dispatch=True,jasa_draft_rust=True)
  flags=['TERAFLOW_RUST_SIMPAN_KEDUA','TERAFLOW_RUST_SIMPAN_SEMENTARA','TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA']
  for name in flags:os.environ[name]='0'
  id=await ticket();p=await B.payload(c,id);r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')=='laravel-rust',r.text
  for name in flags:os.environ[name]='1'
  record('only-jasa-finish-enabled',rust=True)
  id=await ticket();p=await B.payload(c,id);before=await B.snapshot(id);original=rr._KLIEN.post
  async def foreign(*args,**kw):
   headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C
   raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:r=await B.post(c,id,p);assert r.status_code==403 and await B.snapshot(id)==before,r.text
  finally:rr._KLIEN.post=original
  record('signed-foreign-company',http=403,no_write=True)
  async def revoked(*args,**kw):
   async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   return await original(*args,**kw)
  rr._KLIEN.post=revoked
  try:r=await B.post(c,id,p);assert r.status_code==403 and await B.snapshot(id)==before,r.text
  finally:
   rr._KLIEN.post=original
   async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
  record('access-revoked-after-plan',http=403,no_write=True)
  id=await ticket(2);p=await B.payload(c,id);before=await B.untouched_tables()
  async with Session()as db:count=await db.scalar(select(func.count()).select_from(T))
  assert (await B.post(c,id,p)).status_code==200 and await B.untouched_tables()==before
  async with Session()as db:assert await db.scalar(select(func.count()).select_from(T))==count
  record('same-ticket-no-other-tables-write',unchanged_tables=len(before))
  id=await B.ticket();p=await B.payload(c,id);r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')=='laravel-rust',r.text
  record('regular-finish-regression',rust=True)
async def browser_flow():
 import uvicorn
 from playwright.async_api import async_playwright,expect
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
 server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
 while not server.started:await asyncio.sleep(.02)
 profiles=[]
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
    os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_JASA']='1'
    customer=1 if width==390 else 2;id=await ticket(customer);path=f'/timbangan/tiket/{id}';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce')
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda r:r.abort());await ctx.route('https://fonts.gstatic.com/**',lambda r:r.abort())
    page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     await page.goto(origin+'/timbangan/tiket');await page.locator(f'a[href="{path}"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
     await expect(page.locator('body')).to_contain_text('Pemilik sintetis '+str(customer));await expect(page.locator('body')).to_contain_text('titipan')
     await page.locator('[name="berat_kg"]').fill('5.000')
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:await page.locator('button[value="selesai"]').click()
     response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust',(response.status,await response.text())
     await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await expect(page.locator('body')).to_contain_text('9.950');await expect(page.locator('body')).to_contain_text('Pemilik sintetis '+str(customer))
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
     snap=await owner(id,customer);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1 and snap['timbang1_kg']=='15000.0';assert not errors,errors
     profiles.append(dict(mode=mode,width=width,customer=customer,entry='Tiket Aktif',finish_rust=True,one_history_ticket=True,owner_titipan=True))
    except Exception:
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content());raise
    finally:await ctx.close()
   await browser.close()
  record('browser-jasa-finish',engine='Chromium',profiles=profiles,physical_scale=False)
 finally:server.should_exit=True;await task;sock.close()
async def cutover():
 import uvicorn,shutil
 shutil.copytree(ROOT/'frontend/dist',ROOT/'tools/native69/frontend/dist',dirs_exist_ok=True)
 from playwright.async_api import async_playwright,expect
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
 id=await ticket();path=f'/timbangan/tiket/{id}';old=None;server=None;task=None
 os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_JASA']='1'
 async def candidate_build():return {'commit':'candidate'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 log=(OUT/'cutover-old69.log').open('w')
 try:
  old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/jasa_finish_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release69-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
  async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=1)as probe:
   for _ in range(150):
    try:
     r=await probe.get('/__fixture_build')
     if r.status_code==200:assert r.json()['commit']=='0c61150b2f92697bc5f40e58c502ebde215f04a6';break
    except httpx.HTTPError:pass
    assert old.returncode is None;await asyncio.sleep(.05)
   else:raise AssertionError('old69 fixture did not start')
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
   page=await ctx.new_page()
   try:
    await page.goto(origin+'/timbangan/tiket');await page.locator(f'a[href="{path}"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
    await expect(page.locator('[data-fw-hasil]')).to_be_visible()
    await page.locator('[name="berat_kg"]').fill('5.000');key=await page.locator('[name="kunci"]').input_value();doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
    await ctx.set_offline(True);await page.locator('button[value="selesai"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
    queued=await page.evaluate('window.timbanganLuring.antrean()');assert queued[0]['kunci']==key
    async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None
    old.terminate();await asyncio.wait_for(old.wait(),12);old=None
    server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
    while not server.started:await asyncio.sleep(.02)
    async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate'
    async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:
     await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
    response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust',(response.status,await response.text())
    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
    assert await page.evaluate('window.__fixtureDocument')==doc
    rows=await page.evaluate('window.timbanganLuring.antrean()');assert rows[0]['kunci']==key
    snap=await owner(id,1);assert snap['status_tiket']=='SELESAI'and snap['audits'].count('SIMPAN_TIMBANG_2')==1
    await page.screenshot(path=str(OUT/'cutover-same-tab-confirmed.png'),full_page=False)
    await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
    record('exact69-offline-queue-same-tab-cutover',old_commit='0c61150b2f92697bc5f40e58c502ebde215f04a6',old_source_and_binary=True,old_frontend='react',old_tested_assets=True,queued_before_update=True,document_unchanged_until_ack=True,origin_same=True,same_key=True,new_rust_http=200,one_audit=True,one_history_ticket=True)
   finally:await ctx.close();await browser.close()
 finally:
  if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
  if server:server.should_exit=True
  if task:await task
  log.close();sock.close()
async def main():
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('second_jasa_save_v1')is True
  phase=os.getenv('SAVE_PHASE')
  if phase=='cutover':
   await cutover()
  else:
   if phase!='browser':await transactions()
   (OUT/f'transactions-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False),indent=2))
   if phase!='transactions':await browser_flow()
   if C==41 and phase!='transactions':await cutover()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False),indent=2))
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
