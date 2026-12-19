"""Direct Partai finish single/multi: Native effects and atomic final receipt."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
from app.timbangan import logic
import partai_create_entry as P
import partai_variants_entry as V
import partai_multi_entry as M
import partai_append_entry as A
B,ROOT,OUT,C=P.B,P.ROOT,P.OUT,P.C
Session,rr,T=P.Session,P.rr,P.T
KINDS=('MENIR_MASUK','BEKATUL_MASUK','REJECT_MASUK','HS_0123456789ABCDE_MASUK','HS_FEDCBA987654321_MASUK');FLAG='TERAFLOW_RUST_PARTAI_BUAT_EKSTERNAL';ENDPOINT=P.ENDPOINT;results=[]
def path(k):return M.path(k)
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def payload(c,k,**opts):return await V.payload(c,k,**{'berat_kg':['12,345','20','7,5'],'jumlah_karung':'3','aksi':'selesai',**opts})
async def post(c,k,p,**h):return await V.post(c,k,p,**h)
async def state(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None)
 async with Session()as db:
  t=await db.get(T,id);assert t.jenis_kode in KINDS and t.cara_timbang=='PARTAI'and t.arah=='MASUK'and t.status_tiket=='SELESAI'and t.status_transaksi=='AKTIF'and not t.jasa and t.supplier_id==1 and t.pelanggan_id is None and t.timbang2_kg is None and t.timbang2_petugas_id==101 and t.timbang2_waktu_sistem is not None
  d['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah))for a in(await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
 return d
async def delta(before,after,n):
 for table,amount in {'timbangan_transaksi':1,'timbangan_muatan':1,'timbangan_penimbangan':n,'timbangan_audit':2+(n>1),'proses_terpadu':1,'timbangan_kiriman':1}.items():assert after[table]==before[table]+amount,(table,before,after)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat()
  for k in KINDS:
   for weights,qty in [(['12,345'],'3'),(['3','3','3'],'3'),(['12,345','0,0005','0,0005'],'1'),(['400','400','400'],'100'),(['123,4567','','0,0005','12,3456'],'3'),(['2,5','2,5'],'2')]:
    p,q=await payload(c,k,berat_kg=weights,jumlah_karung=qty),await payload(c,k,berat_kg=weights,jumlah_karung=qty);os.environ[FLAG]='0';x=await post(c,k,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,k,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-external-writer')=='laravel-rust',(k,weights,x.status_code,x.text,y.status_code,y.text)
    a,b=await state(P.ident(x.json())),await state(P.ident(y.json()));assert a==b,(k,weights,a,b);assert x.json()['pesan']==y.json()['pesan']=='Timbangan selesai.'and '/transaksi/'in y.json()['tujuan'];n=len([w for w in weights if w.strip()]);assert len(b['steps'])==n and [v['aksi']for v in b['audits']]==['SIMPAN_TIMBANG_1']+(['TAMBAH_PENIMBANGAN']if n>1 else[])+['SELESAI_PARTAI']
    record('native-rust-direct-finish-parity',kind=k,weights=weights,karung=qty,rows=n,all_final_fields_cargo_audits_process_equal=True)
   for qty in ['','0','-1','1,5','nan']:
    p=await payload(c,k,jumlah_karung=qty);before=await P.counts();n=await P.numbers();z=await post(c,k,p);assert z.status_code==422 and await P.counts()==before and await P.numbers()==n,(k,qty,z.text);record('direct-finish-invalid-karung-before-ticket',kind=k,karung=qty)
   for weights in [['12','501'],['12','20','0'],['12','20','nan']]:
    p=await payload(c,k,berat_kg=weights);before=await P.counts();z=await post(c,k,p);assert z.status_code==422 and await P.counts()==before,(k,weights,z.text);record('direct-finish-invalid-reading-no-partial-write',kind=k,weights=weights)
   p=await payload(c,k,berat_kg=['3','3','3']);before=await P.counts();zs=await asyncio.gather(*(post(c,k,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];await delta(before,await P.counts(),3);after=await P.counts();assert (await post(c,k,{**p,'jumlah_karung':'4'})).status_code==409 and await P.counts()==after;record('direct-finish-identical-parallel-one-finalization',kind=k,parallel=4,rows=3,canonical_audits=3)
   p,q=await payload(c,k),await payload(c,k);zs=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 for z in zs)and P.ident(zs[0].json())!=P.ident(zs[1].json());after=await P.counts();n=await P.numbers();retry=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 and z.json()==first.json()for z,first in zip(retry,zs))and await P.counts()==after and await P.numbers()==n;record('two-direct-finish-forms-distinct-intents',kind=k,no_third_ticket=True)
   for gate in ['capability','flag']:
    p=await payload(c,k);oldcaps=dict(rr._KEMAMPUAN);original=rr._KLIEN.post;calls=[]
    async def spy(*args,**kw):
     if args[0]==ENDPOINT:calls.append(args[0])
     return await original(*args,**kw)
    rr._KLIEN.post=spy
    if gate=='capability':rr._KEMAMPUAN.pop('partai_create_external_v1')
    else:os.environ[FLAG]='0'
    try:z=await post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-external-writer')is None and not calls,z.text
    finally:rr._KLIEN.post=original;rr._KEMAMPUAN=oldcaps;os.environ[FLAG]='1'
    record('direct-finish-old-capability-or-flag-native-before-dispatch',kind=k,gate=gate)
   p=await payload(c,k);original=rr._KLIEN.post
   async def lost(*args,**kw):
    z=await original(*args,**kw)
    if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic final committed ACK lost')
    return z
   rr._KLIEN.post=lost
   try:z=await post(c,k,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=original
   before=await P.counts();n=await P.numbers();z=await post(c,k,p);assert z.status_code==200 and await P.counts()==before and await P.numbers()==n;record('direct-finish-ack-lost-same-result',kind=k)
   id=P.ident(z.json());f=ROOT/'tools'/f'direct-finish-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,path=path(k),payload=p,answer=z.json())))
   try:
    child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_external_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release80-reader')});assert await child.wait()==0
   finally:f.unlink(missing_ok=True)
   assert await P.counts()==before;record('exact80-replay-direct-final-receipt-detail',kind=k)
   for fault in ['final_update','final_audit']:
    p=await payload(c,k);before=await P.counts();n=await P.numbers();table,event,condition=('timbangan_transaksi','UPDATE',"NEW.status_tiket='SELESAI'")if fault=='final_update'else('timbangan_audit','INSERT',"NEW.aksi='SELESAI_PARTAI'")
    async with Session()as db:
     await db.execute(text(f"CREATE FUNCTION fixture_fail_direct() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF {condition} THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_fail BEFORE {event} ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_fail_direct()'));await db.commit()
    try:z=await post(c,k,p);assert z.status_code==503 and await P.counts()==before and await P.numbers()==n,(fault,z.text)
    finally:
     async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_fail_direct()'));await db.commit()
    assert (await post(c,k,p)).status_code==200;record('direct-finish-whole-transaction-rollback',kind=k,location=fault)
   p=await payload(c,k);protected=await P.outside();z=await post(c,k,p);assert z.status_code==200 and await P.outside()==protected;record('direct-finish-no-stock-order-shared-receipt-effects',kind=k,outside_tables=len(protected))
   id=P.ident(z.json());d=await V.raw(id);before=await P.counts();late={'kunci':str(uuid.uuid4()),'berat_kg':'20','jumlah_karung':'','aksi':'sementara'};x=await A.post(c,id,late);assert x.status_code==422 and await V.raw(id)==d and await P.counts()==before;assert (await c.get(f'/timbangan/partai/{id}')).status_code==303 and (await c.get(f'/timbangan/transaksi/{id}')).status_code==200;record('closed-direct-ticket-cannot-append-or-duplicate-final',kind=k,http=422)
  ps=[await payload(c,k)for k in KINDS];zs=await asyncio.gather(*(post(c,k,p)for k,p in zip(KINDS,ps)));assert all(z.status_code==200 for z in zs);ids=[P.ident(z.json())for z in zs]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(ids))==len(set(codes))==5;record('five-direct-finish-commodities-unique-number-series',unique_tickets=5,unique_numbers=5)
  for mode in ['queued','plain']:
   k=KINDS[0];p=await payload(c,k);original=rr._KLIEN.post;done=False
   async def race(*args,**kw):
    nonlocal done
    if args[0]==ENDPOINT and not done:
     done=True
     if mode=='queued':
      os.environ[FLAG]='0'
      try:z=await post(c,k,p);assert z.status_code==200,z.text
      finally:os.environ[FLAG]='1'
     else:z=await c.post(path(k),data=p);assert z.status_code==303,z.text
     P.resign(kw)
    return await original(*args,**kw)
   rr._KLIEN.post=race
   try:z=await post(c,k,p);assert z.status_code==(200 if mode=='queued'else 409),z.text
   finally:rr._KLIEN.post=original
   if mode=='queued':assert len((await state(P.ident(z.json())))['audits'])==3
   else:
    before=await P.counts();z=await post(c,k,p);assert z.status_code==422 and await P.counts()==before,z.text
   record('direct-finish-native-race-canonical-boundary',mode=mode,retry_http=200 if mode=='queued'else 422)
  p=await payload(c,KINDS[0]);before=await P.counts();original=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]==ENDPOINT:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((4-len(raw)%4)%4)));claim['company_id']=C+1;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,KINDS[0],p);assert z.status_code==403 and await P.counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('direct-finish-foreign-company-rejected',http=403)
async def check_result(page,origin,id):
 from playwright.async_api import expect
 await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*')
 await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible()
 await page.goto(origin+'/timbangan/transaksi?tab=partai');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)

async def browser_prepare(page,origin,k,mode,batch=True):
 P.PATH=path(k);key=await P.browser_prepare(page,origin,mode)
 if batch:
  await page.locator('#tambah-berat').click();await page.locator('#tambah-berat').click();fields=page.locator('[name="berat_kg"]');assert await fields.count()==3
  for i,v in enumerate(['12,345','12,345','7,5']):await fields.nth(i).fill(v)
 await page.locator('[name="jumlah_karung"]').fill('3')
 return key
async def saved_answer(key):
 # A fast UI redirect may evict Chromium's response body. Observe the committed receipt from the UI's intent.
 from app.timbangan.models import TimbanganKiriman
 async with Session()as db:
  row=await db.get(TimbanganKiriman,key);assert row is not None and row.jawaban
  data=json.loads(row.jawaban);assert data['kunci']==key and data['tersimpan']is True;return data

async def browser_flow():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0;skip=int(os.getenv('UI_SKIP','0'))
    for k in KINDS:
     for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
      index+=1
      if index<=skip:continue
      os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
      try:
       batch=(mode=='react')==(width==390);nrows=3 if batch else 1;key=await browser_prepare(page,origin,k,mode,batch);before=await P.counts();await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-batch-form.png'),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('button[value="selesai"]').click()
       z=await pending.value;data=await saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-partai-external-writer')=='laravel-rust'and data['kunci']==key,(z.status,data);id=P.ident(data);await delta(before,await P.counts(),nrows);snap=await state(id);assert len(snap['steps'])==nrows and len(snap['audits'])==2+(nrows>1);await check_result(page,origin,id);await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-closed-ticket.png'),full_page=True);assert not errors,errors;record('operator-add-two-fields-batch-finish-detail-history',kind=k,mode=mode,width=width,rows=nrows,audits=2+(nrows>1),one_closed_ticket=True)
      except Exception:
       await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{k}-{mode}-{width}-failure.html').write_text(await page.content());raise
      finally:await ctx.close()
   finally:await browser.close()
async def ack_browser():
 from playwright.async_api import async_playwright,expect
 k=KINDS[0];os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());original=rr._KLIEN.post
   try:
    key=await browser_prepare(page,origin,k,'react');doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts()
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic batch ACK loss')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('button[value="selesai"]').click()
    z=await pending.value;assert z.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await delta(before,await P.counts(),3);after=await P.counts();n=await P.numbers();assert await page.evaluate('window.__fixtureDocument')==doc
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    z=await pending.value;data=await saved_answer(key);assert z.status==200 and data['kunci']==key and await P.counts()==after and await P.numbers()==n;id=P.ident(data);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.screenshot(path=str(OUT/'multi-ack-recovered.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await check_result(page,origin,id);record('mobile-batch-ack-loss-ui-sync',kind=k,width=390,three_rows_three_audits_one_ticket=True,same_key=True)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()

async def old_queue_cutover():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def candidate_build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 for k,mode,width in zip(KINDS,['native','react','react','native','react'],[390,1280,390,1280,1280]):
  temporary=k in (KINDS[1],KINDS[-1]);P.PATH=path(k);os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'cutover-old80-{k}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_external_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release80-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='6855ac48e2e15e5e2e14f8313250c9fa5b0bb6be';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old80 did not start')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     key=await browser_prepare(page,origin,k,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();protected=await P.outside();await ctx.set_offline(True);await page.locator('button[value="'+('sementara'if temporary else'selesai')+'"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;data=await saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-partai-external-writer')=='laravel-rust'and data['kunci']==key,(z.status,data);id=P.ident(data);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await P.outside()==protected;await (temp_delta if temporary else delta)(before,await P.counts(),3);snap=await any_state(id);assert len(snap['audits'])==(2 if temporary else 3)and len(snap['steps'])==3;await page.screenshot(path=str(OUT/f'cutover-{k}-{mode}-{width}.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await (P.check_result if temporary else check_result)(page,origin,id);record('exact80-variant-offline-same-tab-cutover',kind=k,mode=mode,width=width,same_origin_document_key=True,temporary=temporary,one_ticket_number_three_rows=True,canonical_audits=2 if temporary else 3,local_source_binary_not_extracted_image=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()


async def rollback_flags():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for k in KINDS:
   p=await payload(c,k);z=await post(c,k,p);assert z.status_code==200
   id=P.ident(z.json());snap=await V.raw(id);before=await P.counts();n=await P.numbers();os.environ[FLAG]='0'
   try:
    retry=await post(c,k,p);assert retry.status_code==200 and retry.json()==z.json() and await V.raw(id)==snap and await P.counts()==before and await P.numbers()==n
    assert (await c.get(f'/timbangan/transaksi/{id}')).status_code==200
   finally:os.environ[FLAG]='1'
   record('flag-off-replay-read-closed-ticket-no-extra-write',kind=k)
  # Restart only the synthetic Rust child with its backend flag off. Keep bridge on to exercise post-preflight rejection.
  await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1';p=await payload(c,KINDS[0]);before=await P.counts();n=await P.numbers()
  z=await post(c,KINDS[0],p);assert z.status_code==409 and await P.counts()==before and await P.numbers()==n,z.text
  await rr.tutup();await rr.mulai();z=await post(c,KINDS[0],p);assert z.status_code==200,z.text
  record('backend-flag-off-no-new-ticket-retry-after-enable',http_disabled=409)
  before=await P.counts();z=await c.get('/timbangan/pilih/KELUAR?partai=1');assert z.status_code==303 and z.headers['location'].endswith('/timbang/PENGIRIMAN') and await P.counts()==before
  record('KELUAR-selector-remains-shared-PENGIRIMAN',http=303,no_write=True)
  from app.timbangan.models import TimbanganJenis
  from dataclasses import asdict,replace
  k=KINDS[2]
  async with Session()as db:db.add(TimbanganJenis(**asdict(replace(logic.JENIS_PETA['BROKEN_MASUK'],kode=k,nama='Aturan lokal sintetis',sumber_tara=logic.TARA_TETAP,tara_tetap_kg=0.33)),status='aktif',urutan=10000));await db.commit()
  try:
   p,q=await payload(c,k),await payload(c,k);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat();os.environ[FLAG]='0';x=await post(c,k,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,k,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and await state(P.ident(x.json()))==await state(P.ident(y.json()))
   record('existing-local-rule-external-native-parity',kind=k,tara_fixed_kg=0.33)
  finally:
   async with Session()as db:await db.execute(text('DELETE FROM timbangan_jenis WHERE kode=:k'),{'k':k});await db.commit()


async def any_state(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None)
 async with Session()as db:
  t=await db.get(T,id);assert t.jenis_kode in KINDS and t.arah=='MASUK' and t.cara_timbang=='PARTAI' and t.supplier_id==1 and t.pelanggan_id is None and not t.jasa
  d['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah))for a in(await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
 return d
async def temp_delta(before,after,n):
 for table,amount in {'timbangan_transaksi':1,'timbangan_muatan':1,'timbangan_penimbangan':n,'timbangan_audit':1+(n>1),'proses_terpadu':1,'timbangan_kiriman':1}.items():assert after[table]==before[table]+amount,(table,before,after)
async def temporary_and_master():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat()
  for k in KINDS:
   for weights,qty in [(['12,345'],''),(['3','3','3'],'3'),(['0,0005','0,0005','0,0005'],'0'),(['123,4567','','0,0005','12,3456'],'5')]:
    p,q=await payload(c,k,berat_kg=weights,jumlah_karung=qty,aksi='sementara'),await payload(c,k,berat_kg=weights,jumlah_karung=qty,aksi='sementara');os.environ[FLAG]='0';x=await post(c,k,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,k,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-external-writer')=='laravel-rust',(k,x.text,y.text)
    a,b=await any_state(P.ident(x.json())),await any_state(P.ident(y.json()));assert a==b and a['status_tiket']=='TERBUKA'and x.json()['pesan']==y.json()['pesan'],(k,a,b);record('temporary-external-native-parity',kind=k,weights=weights,karung=qty)
   # One operator flow keeps its original identity through later readings and finalization.
   for combined in [False,True]:
    p=await payload(c,k,aksi='sementara');z=await post(c,k,p);assert z.status_code==200;id=P.ident(z.json());initial=z.json()
    if not combined:
     q=await A.payload(c,id,berat_kg='20',jumlah_karung='4');assert(await A.post(c,id,q)).status_code==200
    q=await A.payload(c,id,berat_kg='7,5'if combined else'',jumlah_karung='4',aksi='selesai');z=await A.post(c,id,q);assert z.status_code==200,z.text;d=await V.raw(id);assert d['ticket']['status_tiket']=='SELESAI'and len(d['steps'])==4 and len(d['audits'])==4
    before=await P.counts();assert(await post(c,k,p)).json()==initial and await V.raw(id)==d and await P.counts()==before;record('external-create-lifecycle-initial-receipt-replay',kind=k,combined_last_reading=combined,four_readings_four_audits=True)
   p=await payload(c,k,aksi='sementara');before=await P.counts();zs=await asyncio.gather(*(post(c,k,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs);await temp_delta(before,await P.counts(),3);record('temporary-external-parallel',kind=k,parallel=4)
   # Receipt replay remains valid after a catalog entry is disabled; a new intent does not.
   id=P.ident(zs[0].json());masterkey='jenis_hasil_samping:'+k.removesuffix('_MASUK').lower()
   async with Session()as db:original=await db.scalar(text('SELECT nilai FROM setelan_pabrik WHERE kunci=:k'),{'k':masterkey})
   disabled=json.dumps({**json.loads(original),'aktif':False})
   async with Session()as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'k':masterkey,'v':disabled});await db.commit()
   try:
    before=await P.counts();retry=await post(c,k,p);assert retry.status_code==200 and retry.json()==zs[0].json()and await P.counts()==before
    new=await payload(c,k);z=await post(c,k,new);assert z.status_code==422 and await P.counts()==before,z.text
   finally:
    async with Session()as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'k':masterkey,'v':original});await db.commit()
   record('inactive-master-replay-existing-but-no-new-intent',kind=k)
   for field,value in [('aktif',False),('nama','Nama sintetis berubah'),('bentuk','curah'if json.loads(original)['bentuk']=='karung'else'karung')]:
    p=await payload(c,k);before=await P.counts();n=await P.numbers();original_post=rr._KLIEN.post
    async def stale(*args,**kw):
     if args[0]==ENDPOINT:
      async with Session()as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'k':masterkey,'v':json.dumps({**json.loads(original),field:value})});await db.commit()
     return await original_post(*args,**kw)
    rr._KLIEN.post=stale
    try:z=await post(c,k,p);assert z.status_code==409 and await P.counts()==before and await P.numbers()==n,z.text
    finally:
     rr._KLIEN.post=original_post
     async with Session()as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'k':masterkey,'v':original});await db.commit()
    record('external-master-changed-after-preflight',kind=k,field=field,http=409)
   p=await payload(c,k);protected=await P.outside();before=await P.counts();z=await post(c,k,p);assert z.status_code==200 and await P.outside()==protected;record('external-populated-stock-orders-receipts-unchanged',kind=k,outside_tables=len(protected))
   p=await payload(c,k,aksi='sementara',supplier_id='999999');before=await P.counts();z=await post(c,k,p);assert z.status_code==422 and await P.counts()==before;record('external-missing-supplier-no-ticket',kind=k)
   # Existing no-queue form remains Native for the new family too.
   p=await payload(c,k);z=await c.post(path(k),data=p);assert z.status_code==303 and z.headers.get('x-teraflow-partai-external-writer')is None;record('external-without-queue-stays-native',kind=k)
  # An optional local rule appearing after preflight invalidates the absent-row snapshot.
  from app.timbangan.models import TimbanganJenis
  from dataclasses import asdict,replace
  k=KINDS[-1];p=await payload(c,k);before=await P.counts();original_post=rr._KLIEN.post
  async def new_local_rule(*args,**kw):
   if args[0]==ENDPOINT:
    async with Session()as db:db.add(TimbanganJenis(**asdict(replace(logic.JENIS_PETA['BROKEN_MASUK'],kode=k,nama='Aturan lokal sintetis')),status='aktif',urutan=10000));await db.commit()
   return await original_post(*args,**kw)
  rr._KLIEN.post=new_local_rule
  try:z=await post(c,k,p);assert z.status_code==409 and await P.counts()==before,z.text
  finally:
   rr._KLIEN.post=original_post
   async with Session()as db:await db.execute(text('DELETE FROM timbangan_jenis WHERE kode=:k'),{'k':k});await db.commit()
  record('virtual-local-rule-appears-after-preflight',http=409)

async def seed_external():
 async with Session()as db:
  for code,name,shape in [('menir','Menir sintetis','karung'),('bekatul','Bekatul sintetis','curah'),('reject','Reject sintetis','karung'),('hs_0123456789abcde','HS karung sintetis','karung'),('hs_fedcba987654321','HS curah sintetis','curah')]:
   await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai)VALUES(:k,:v) ON CONFLICT(kunci)DO UPDATE SET nilai=excluded.nilai"),{'k':'jenis_hasil_samping:'+code,'v':json.dumps(dict(kode=code,nama=name,bentuk=shape,aktif=True))})
  await db.commit()

async def browser_temporary():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for k in KINDS:
     for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
      os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
      try:
       batch=(mode=='react')==(width==390);nrows=3 if batch else 1;key=await browser_prepare(page,origin,k,mode,batch);before=await P.counts();await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-temporary-form.png'),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('button[value="sementara"]').click()
       z=await pending.value;data=await saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-partai-external-writer')=='laravel-rust'and data['kunci']==key,(z.status,data);id=P.ident(data);await temp_delta(before,await P.counts(),nrows);snap=await any_state(id);assert len(snap['steps'])==nrows and len(snap['audits'])==1+(nrows>1);await P.check_result(page,origin,id);await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-temporary-ticket.png'),full_page=True);assert not errors,errors;record('operator-add-two-fields-temporary-save-detail-active',kind=k,mode=mode,width=width,rows=nrows,audits=1+(nrows>1),one_open_ticket=True)
      except Exception:
       await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{k}-{mode}-{width}-failure.html').write_text(await page.content());raise
      finally:await ctx.close()
   finally:await browser.close()

async def main():
 try:
  await A.seed();await seed_external();await rr.mulai();assert rr._KEMAMPUAN.get('partai_create_external_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='browser-all':await browser_flow();await browser_temporary()
  elif phase=='temporary':await temporary_and_master()
  elif phase=='browser-temporary':await browser_temporary()
  elif phase=='flags':await rollback_flags()
  elif phase=='old-queue':await old_queue_cutover()
  elif phase=='browser':await browser_flow()
  elif phase=='recovery':await ack_browser();await old_queue_cutover()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
