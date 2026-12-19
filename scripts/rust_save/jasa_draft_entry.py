"""Delta: plain rollback gap; queued temporary Jasa only; two synthetic companies."""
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
async def ticket(customer=1,**changes):
 async with Session()as db:
  a=await db.get(B.TimbanganAkun,101)
  t=await B.service.simpan_timbang_pertama(db,akun=a,data=B.service.InputTimbang(kunci=str(uuid.uuid4()),arah='MASUK',jenis_kode='GABAH_KERING',berat_kg=15000,jasa=True,pelanggan_id=customer,nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis',muatan=[B.service.InputMuatan(jenis_kode='GABAH_KERING',jumlah_karung=200,tara_per_karung_kg=.25,berat_acuan_kg=9900)]))
  t.timbang1_waktu-=timedelta(minutes=10)
  for k,v in changes.items():setattr(t,k,v)
  await db.commit();return t.id
async def draft(c,id,**changes):return await B.payload(c,id,aksi='sementara',**changes)
async def owner(id,customer):
 async with Session()as db:
  t=await db.get(T,id);assert t.jasa is True and t.pelanggan_id==customer and t.supplier_id is None and t.jasa_id is None
 snap=await B.snapshot(id);assert snap['process']['jenis_pemilik']=='pelanggan'and snap['process']['id_pemilik']==customer
 return snap
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  # This is a measured baseline #68 behavior, not an assertion that plain retry is safe.
  binary=os.environ['TERAFLOW_RUST_BIN'];await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release68-reader');await rr.mulai()
  id=await B.ticket();p=await draft(c,id)
  for _ in range(2):assert (await c.post(f'/timbangan/tiket/{id}',data=p)).status_code==303
  snap=await B.snapshot(id);assert snap['audits'].count('SIMPAN_SEMENTARA')==2
  async with Session()as db:assert await db.get(K,p['kunci'])is None
  record('plain-regular-68-gap',exact_base='1159a0c27c35fb7df373a368b14d10cf138ad82e',identical_posts=2,temporary_audits=2,receipt_absent=True,not_migrated=True)
  await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
  for customer,opts in [(1,{}),(2,{'jumlah_karung':'0','berat_acuan_kg':'0'}),(1,{'berat_kg':'16000'}),(2,{'tara_per_karung_kg':'0.12345','berat_kg':'5000.0005'})]:
   left,right=await ticket(customer),await ticket(customer);a,b=await draft(c,left,**opts),await draft(c,right,**opts)
   os.environ['TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA']='0';x=await B.post(c,left,a);assert x.status_code==200,x.text
   os.environ['TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA']='1';y=await B.post(c,right,b);assert y.status_code==200 and y.headers.get('x-teraflow-second-writer')=='laravel-rust',(y.status_code,y.text)
   native,rust=await owner(left,customer),await owner(right,customer);assert native==rust,(opts,native,rust)
   assert rust['status_tiket']=='TERBUKA'and rust['checks']==0 and rust['berat_barang_kg']=='None'and rust['timbang1_kg']=='15000.0'
   record('native-rust-jasa-parity',customer=customer,input=opts,exact_snapshot_equal=True,owner_preserved=True,no_official_result=True)
  id=await ticket();p=await draft(c,id);replies=await asyncio.gather(*(B.post(c,id,p)for _ in range(4)))
  assert all(r.status_code==200 and r.json()==replies[0].json()for r in replies),[(r.status_code,r.text)for r in replies]
  snap=await owner(id,1);assert snap['audits'].count('SIMPAN_SEMENTARA')==1
  assert (await B.post(c,id,{**p,'berat_kg':'5010'})).status_code==409 and await B.snapshot(id)==snap
  os.environ['TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA']='0';r=await B.post(c,id,p);assert r.status_code==200 and r.json()==replies[0].json() and await B.snapshot(id)==snap
  os.environ['TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA']='1'
  f=ROOT/'tools'/f'jasa-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=replies[0].json())))
  try:
   child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/jasa_draft_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f)})
   assert await child.wait()==0
  finally:f.unlink(missing_ok=True)
  assert await B.snapshot(id)==snap
  record('parallel-retry-conflict-flag-and-exact-68-rollback',parallel=4,one_audit=True,same_receipt=True,no_schema_downgrade=True)
  p2=await draft(c,id,berat_kg='5010',pelanggan_id='2',jasa='false',supplier_id='1');assert (await B.post(c,id,p2)).status_code==200
  snap=await owner(id,1);assert snap['audits'].count('SIMPAN_SEMENTARA')==2
  record('new-intent-ignores-client-owner-fields',same_ticket=True,customer=1,temporary_intents=2,audits=2)
  done=await B.payload(c,id,berat_kg='5010');r=await B.post(c,id,done);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')is None,r.text
  snap=await owner(id,1);assert snap['status_tiket']=='SELESAI'and snap['audits'].count('SIMPAN_TIMBANG_2')==1
  record('jasa-finish-remains-native',same_ticket=True)
  id=await ticket();p=await draft(c,id);original=rr._KLIEN.post
  async def lost(*a,**kw):
   r=await original(*a,**kw);assert r.status_code==200,r.text
   raise httpx.ReadTimeout('synthetic committed acknowledgement lost')
  rr._KLIEN.post=lost
  try:r=await B.post(c,id,p);assert r.status_code==503,r.text
  finally:rr._KLIEN.post=original
  snap=await owner(id,1);assert snap['audits'].count('SIMPAN_SEMENTARA')==1
  assert (await B.post(c,id,p)).status_code==200 and await B.snapshot(id)==snap
  record('commit-ack-lost',initial_http=503,retry_http=200,one_audit=True)
  # Owner or status changed after preparation: no stale write/receipt survives.
  for update in ["pelanggan_id=2","status_transaksi='VOID'"]:
   id=await ticket();p=await draft(c,id);original=rr._KLIEN.post
   async def stale(*a,**kw):
    async with Session()as db:await db.execute(text('UPDATE timbangan_transaksi SET '+update+',updated_at=now() WHERE id=:id'),{'id':id});await db.commit()
    return await original(*a,**kw)
   rr._KLIEN.post=stale
   try:r=await B.post(c,id,p);assert r.status_code==409,r.text
   finally:rr._KLIEN.post=original
   async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None and await db.get(K,p['kunci'])is None
   record('owner-or-status-stale',change=update,http=409,no_partial_write=True)
  id=await ticket();p=await draft(c,id);before=await B.snapshot(id)
  async with Session()as db:
   code=await db.scalar(text('SELECT kode FROM timbangan_transaksi WHERE id=:id'),{'id':id})
   await db.execute(text("CREATE FUNCTION fixture_fail_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.entitas_id='"+code+"' AND NEW.aksi='SIMPAN_SEMENTARA' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"))
   await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_audit()'));await db.commit()
  r=await B.post(c,id,p);assert r.status_code==503 and await B.snapshot(id)==before,r.text
  async with Session()as db:
   assert await db.get(K,p['kunci'])is None
   await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_audit()'));await db.commit()
  assert (await B.post(c,id,p)).status_code==200
  record('audit-failure-atomic-rollback',same_key_retry=True)
  # Exact old sidecar lacks the new capability. New regular modes remain compatible.
  await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release68-reader')
  try:
   await rr.mulai();assert not rr._KEMAMPUAN.get('second_jasa_draft_v1')
   id=await ticket();p=await draft(c,id);r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')is None,r.text
   id=await B.ticket();p=await draft(c,id);r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')=='laravel-rust',r.text
  finally:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
  record('actual-68-sidecar-new-source',jasa_native_before_dispatch=True,regular_temporary_rust=True)
  # Independent rollout: disabling regular draft must not block eligible Jasa.
  os.environ['TERAFLOW_RUST_SIMPAN_SEMENTARA']='0';id=await ticket();p=await draft(c,id);r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')=='laravel-rust',r.text
  os.environ['TERAFLOW_RUST_SIMPAN_SEMENTARA']='1';record('independent-jasa-flag',regular_draft_disabled=True,jasa_rust=True)
  id=await ticket();p=await draft(c,id);before=await B.snapshot(id);original=rr._KLIEN.post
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
  id=await ticket(2);p=await draft(c,id);before=await B.untouched_tables()
  async with Session()as db:count=await db.scalar(select(func.count()).select_from(T))
  assert (await B.post(c,id,p)).status_code==200 and await B.untouched_tables()==before
  async with Session()as db:assert await db.scalar(select(func.count()).select_from(T))==count
  record('same-ticket-no-stock-master-write',unchanged_tables=len(before),customer=2)
  # A regular finish still uses its existing Rust mode in the new pair.
  id=await B.ticket();p=await B.payload(c,id);r=await B.post(c,id,p);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')=='laravel-rust',r.text
  record('regular-finish-regression',rust=True)
async def boundaries():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  id=await B.ticket();p=await draft(c,id);f=ROOT/'tools'/f'plain-68-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,probe_plain=True)))
  try:
   child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/jasa_draft_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f)})
   assert await child.wait()==0
  finally:f.unlink(missing_ok=True)
  snap=await B.snapshot(id);assert snap['audits'].count('SIMPAN_SEMENTARA')==2
  record('exact-68-source-plain-retry-gap',commit='1159a0c27c35fb7df373a368b14d10cf138ad82e',identical_posts=2,audits=2,receipt_absent=True)
  id=await ticket();p=await draft(c,id);original=rr._KLIEN.post
  async def forbidden(*a,**kw):raise AssertionError('plain Jasa must stay Native')
  rr._KLIEN.post=forbidden
  try:r=await c.post(f'/timbangan/tiket/{id}',data=p);assert r.status_code==303,r.text
  finally:rr._KLIEN.post=original
  snap=await owner(id,1);assert snap['audits'].count('SIMPAN_SEMENTARA')==1
  record('plain-jasa-native-before-dispatch',one_intent_one_audit=True)
  # A signed plan claiming the new Jasa mode cannot write a regular ticket.
  id=await B.ticket();p=await draft(c,id);before=await B.snapshot(id);original=rr._KLIEN.post
  async def wrong_scope(*args,**kw):
   plan=json.loads(kw['json']['payload']);plan['jasa']=True;payload=json.dumps(plan,separators=(',',':'),allow_nan=False);kw['json']={'payload':payload}
   from app.timbangan.timbang_kedua.write.writer import proof
   kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(payload.encode()).hexdigest()})
   return await original(*args,**kw)
  rr._KLIEN.post=wrong_scope
  try:r=await B.post(c,id,p);assert r.status_code==409 and await B.snapshot(id)==before,r.text
  finally:rr._KLIEN.post=original
  record('jasa-mode-regular-ticket-rejected-by-rust',http=409,no_write=True)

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
    os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0'
    os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_JASA']='1'
    customer=1 if width==390 else 2;id=await ticket(customer);path=f'/timbangan/tiket/{id}';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce')
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('https://fonts.googleapis.com/**',lambda r:r.abort());await ctx.route('https://fonts.gstatic.com/**',lambda r:r.abort())
    page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     await page.goto(origin+'/timbangan/tiket');await page.locator(f'a[href="{path}"]').first.click()
     await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
     await expect(page.locator('body')).to_contain_text('Pemilik sintetis '+str(customer));await expect(page.locator('body')).to_contain_text('titipan')
     await page.locator('[name="berat_kg"]').fill('5.000');await page.locator('[name="jumlah_karung"]').fill('0')
     key=await page.locator('[name="kunci"]').input_value()
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:await page.locator('button[value="sementara"]').click()
     response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust',(response.status,await response.text())
     await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=**');await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
     assert await page.locator('[name="kunci"]').input_value()!=key
     snap=await owner(id,customer);assert snap['status_tiket']=='TERBUKA'and snap['timbang2_kg']=='5000.0'and snap['berat_barang_kg']=='None'and snap['checks']==0
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-temporary.png'),full_page=False)
     await page.locator('[name="jumlah_karung"]').fill('200')
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:await page.locator('button[value="selesai"]').click()
     response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')is None,(response.status,await response.text())
     await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await expect(page.locator('body')).to_contain_text('9.950')
     await expect(page.locator('body')).to_contain_text('Pemilik sintetis '+str(customer));await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-detail.png'),full_page=True)
     await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
     snap=await owner(id,customer);assert snap['audits'].count('SIMPAN_SEMENTARA')==snap['audits'].count('SIMPAN_TIMBANG_2')==1 and snap['timbang1_kg']=='15000.0'
     assert not errors,errors
     profiles.append(dict(mode=mode,width=width,customer=customer,entry='Tiket Aktif',temporary_rust=True,finish_native=True,one_history_ticket=True,owner_and_titipan=True))
    except Exception:
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content());raise
    finally:await ctx.close()
   os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1';id=await ticket();path=f'/timbangan/tiket/{id}'
   ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
   page=await ctx.new_page()
   try:
    await page.goto(origin+path);await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
    await page.locator('[name="berat_kg"]').fill('5.000');key=await page.locator('[name="kunci"]').input_value()
    await ctx.set_offline(True);await page.locator('button[value="sementara"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
    async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None
    async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:
     await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
    response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust'
    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
    assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key
    snap=await owner(id,1);assert snap['status_tiket']=='TERBUKA'and snap['audits'].count('SIMPAN_SEMENTARA')==1
    profiles.append(dict(mode='react-offline-online',width=390,customer=1,same_key=True,one_audit=True,open=True))
   finally:await ctx.close()
   await browser.close()
  record('browser-jasa-temporary-to-detail',engine='Chromium',profiles=profiles,physical_scale=False)
 finally:server.should_exit=True;await task;sock.close()
async def main():
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('second_jasa_draft_v1')is True
  if os.getenv('SAVE_PHASE')=='boundaries':
   await boundaries();(OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False),indent=2));return
  if os.getenv('SAVE_PHASE')!='browser':await transactions()
  (OUT/f'transactions-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False),indent=2))
  if os.getenv('SAVE_PHASE')!='transactions':await browser_flow()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False),indent=2))
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
