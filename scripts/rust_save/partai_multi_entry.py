"""Atomic multi-reading temporary creation on five internal incoming commodities."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
import partai_create_entry as P
import partai_variants_entry as V
import partai_append_entry as A
B,ROOT,OUT,C=P.B,P.ROOT,P.OUT,P.C
Session,rr,T=P.Session,P.rr,P.T
KINDS=('GABAH_BASAH','GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK');FLAG='TERAFLOW_RUST_PARTAI_BUAT_MULTI';ENDPOINT=P.ENDPOINT;results=[]
def path(k):return f'/timbangan/partai/{k}/baru'
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def payload(c,k,**opts):return await V.payload(c,k,**{'berat_kg':['12,345','20','7,5'],**opts})
async def post(c,k,p,**h):return await V.post(c,k,p,**h)
async def state(id):return await V.state(id)
async def delta(before,after,n):
 for table,amount in {'timbangan_transaksi':1,'timbangan_muatan':1,'timbangan_penimbangan':n,'timbangan_audit':2,'proses_terpadu':1,'timbangan_kiriman':1}.items():assert after[table]==before[table]+amount,(table,before,after)
async def keys(id):
 async with Session()as db:return list(await db.scalars(text('SELECT kunci_baris FROM timbangan_penimbangan WHERE transaksi_id=:id ORDER BY urutan'),{'id':id}))
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat()
  for k in KINDS:
   for weights,qty in [(['12,345','20','7,5'],''),(['3','3','3'],'3'),(['0,0005','0,0005','0,0005'],'0'),(['123,4567','','0,0005','12,3456'],'5'),(['400','400','400'],'3')]:
    p,q=await payload(c,k,berat_kg=weights,jumlah_karung=qty),await payload(c,k,berat_kg=weights,jumlah_karung=qty);os.environ[FLAG]='0';x=await post(c,k,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,k,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-multi-writer')=='laravel-rust',(k,weights,x.text,y.text)
    a,b=await state(P.ident(x.json())),await state(P.ident(y.json()));assert a==b,(k,weights,a,b);assert x.json()['pesan']==y.json()['pesan'];n=len([w for w in weights if w.strip()]);assert len(b['steps'])==n and [v['aksi']for v in b['audits']]==['SIMPAN_TIMBANG_1','TAMBAH_PENIMBANGAN'];assert await keys(P.ident(y.json()))==[None]+[q['kunci']+'#'+str(i)for i in range(n-1)]
    record('native-rust-multi-parity',kind=k,weights=weights,karung=qty,rows=n,all_ticket_cargo_readings_audits_process_and_message_equal=True)
   for weights in [['12','501'],['12','20','0'],['12','20','-1'],['12','20','nan']]:
    p=await payload(c,k,berat_kg=weights);before=await P.counts();n=await P.numbers();z=await post(c,k,p);assert z.status_code==422 and await P.counts()==before and await P.numbers()==n,(k,weights,z.text);record('invalid-last-or-additional-reading-no-partial-write',kind=k,weights=weights)
   p=await payload(c,k,jumlah_karung='1,5');before=await P.counts();z=await post(c,k,p);assert z.status_code==422 and await P.counts()==before;record('invalid-batch-karung-no-write',kind=k)
   p=await payload(c,k,berat_kg=['3','3','3']);before=await P.counts();zs=await asyncio.gather(*(post(c,k,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];await delta(before,await P.counts(),3);id=P.ident(zs[0].json());assert len((await state(id))['steps'])==3;after=await P.counts();n=await P.numbers();assert (await post(c,k,{**p,'berat_kg':['3','3','4']})).status_code==409 and await P.counts()==after and await P.numbers()==n;record('identical-batch-parallel-same-weights-not-deduplicated',kind=k,parallel=4,rows=3,canonical_audits=2)
   p,q=await payload(c,k),await payload(c,k);zs=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 for z in zs)and P.ident(zs[0].json())!=P.ident(zs[1].json());after=await P.counts();n=await P.numbers();retries=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 and z.json()==old.json()for z,old in zip(retries,zs))and await P.counts()==after and await P.numbers()==n;record('two-batch-forms-before-save-distinct-intents',kind=k,no_third_ticket=True)
   for gate in ['capability','flag']:
    p=await payload(c,k);oldcaps=dict(rr._KEMAMPUAN);original=rr._KLIEN.post;calls=[]
    async def spy(*args,**kw):
     if args[0]==ENDPOINT:calls.append(args[0])
     return await original(*args,**kw)
    rr._KLIEN.post=spy
    if gate=='capability':rr._KEMAMPUAN.pop('partai_create_multi_v1')
    else:os.environ[FLAG]='0'
    try:z=await post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-multi-writer')is None and not calls,z.text
    finally:rr._KLIEN.post=original;rr._KEMAMPUAN=oldcaps;os.environ[FLAG]='1'
    record('old-capability-or-disabled-multi-stays-native-before-dispatch',kind=k,gate=gate)
   # Single-reading behavior remains on#77/#78 regardless of the new flag.
   os.environ[FLAG]='0';p=await payload(c,k,berat_kg='12,345');z=await post(c,k,p);os.environ[FLAG]='1';assert z.status_code==200 and z.headers.get('x-teraflow-partai-create-writer')=='laravel-rust'and z.headers.get('x-teraflow-partai-multi-writer')is None;record('single-reading-control-unchanged',kind=k)
   p=await payload(c,k);original=rr._KLIEN.post
   async def lost(*args,**kw):
    z=await original(*args,**kw)
    if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic batch committed ACK lost')
    return z
   rr._KLIEN.post=lost
   try:z=await post(c,k,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=original
   before=await P.counts();n=await P.numbers();z=await post(c,k,p);assert z.status_code==200 and await P.counts()==before and await P.numbers()==n;record('batch-ack-lost-same-intent-replay',kind=k)
   id=P.ident(z.json());f=ROOT/'tools'/f'multi-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,path=path(k),payload=p,answer=z.json())))
   try:
    child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_multi_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release78-reader')});assert await child.wait()==0
   finally:f.unlink(missing_ok=True)
   assert await P.counts()==before;record('exact78-native-replay-new-batch-receipt',kind=k)
   for fault in ['row','append_audit']:
    p=await payload(c,k);before=await P.counts();n=await P.numbers();table,condition=('timbangan_penimbangan','NEW.urutan=3')if fault=='row'else('timbangan_audit',"NEW.aksi='TAMBAH_PENIMBANGAN'")
    async with Session()as db:
     await db.execute(text(f"CREATE FUNCTION fixture_fail_batch() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF {condition} THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_fail BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_fail_batch()'));await db.commit()
    try:z=await post(c,k,p);assert z.status_code==503 and await P.counts()==before and await P.numbers()==n,(fault,z.text)
    finally:
     async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_fail_batch()'));await db.commit()
    assert (await post(c,k,p)).status_code==200;record('batch-all-or-nothing-fault',kind=k,location=fault,ticket_number_cargo_all_rows_both_audits_process_receipt_rolled_back=True)
   p=await payload(c,k);protected=await P.outside();z=await post(c,k,p);assert z.status_code==200 and await P.outside()==protected;record('batch-populated-stock-orders-contract-unchanged',kind=k,outside_tables=len(protected))
   # Later legitimate weights and close must survive a replay of the original batch intent.
   answer=z.json();id=P.ident(answer);original_rows=(await V.raw(id))['steps'];add=await A.payload(c,id,berat_kg='20');assert (await A.post(c,id,add)).status_code==200;close=await A.payload(c,id,berat_kg='7,5',jumlah_karung='3',aksi='selesai');assert (await A.post(c,id,close)).status_code==200;d=await V.raw(id);assert d['ticket']['status_tiket']=='SELESAI'and len(d['steps'])==5 and len(d['audits'])==5 and d['steps'][:3]==original_rows
   before=await P.counts();z=await post(c,k,p);assert z.status_code==200 and z.json()==answer and await V.raw(id)==d and await P.counts()==before;record('batch-create-add74-close76-original-replay',kind=k,five_rows_five_canonical_audits=True)
  ps=[await payload(c,k)for k in KINDS];zs=await asyncio.gather(*(post(c,k,p)for k,p in zip(KINDS,ps)));assert all(z.status_code==200 for z in zs);ids=[P.ident(z.json())for z in zs]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(ids))==len(set(codes))==5;record('five-batch-commodities-share-number-series',unique_tickets=5,unique_numbers=5)
  before=await P.counts();assert (await post(c,'BERAS_PK',ps[0])).status_code==409 and await P.counts()==before;record('batch-intent-cannot-cross-commodity',http=409)
  # Native may win after preflight; the same receipt or canonical row key governs the retry.
  for mode in ['queued','plain']:
   k='GABAH_BASAH';p=await payload(c,k);original=rr._KLIEN.post;done=False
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
   if mode=='plain':z=await post(c,k,p);assert z.status_code==200,z.text
   id=P.ident(z.json());d=await state(id);assert len(d['steps'])==3 and len(d['audits'])==2;record('batch-native-race-same-canonical-ticket',mode=mode)
  p=await payload(c,'BERAS_PK');before=await P.counts();original=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]==ENDPOINT:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((4-len(raw)%4)%4)));claim['company_id']=C+1;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,'BERAS_PK',p);assert z.status_code==403 and await P.counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('batch-foreign-company-rejected',http=403)
async def browser_prepare(page,origin,k,mode):
 P.PATH=path(k);key=await P.browser_prepare(page,origin,mode)
 await page.locator('#tambah-berat').click();await page.locator('#tambah-berat').click();fields=page.locator('[name="berat_kg"]');assert await fields.count()==3
 for i,v in enumerate(['12,345','12,345','7,5']):await fields.nth(i).fill(v)
 return key
async def browser_flow():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for k in KINDS:
     for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
      os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
      try:
       key=await browser_prepare(page,origin,k,mode);before=await P.counts();await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-batch-form.png'),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('button[value="sementara"]').click()
       z=await pending.value;data=await z.json();assert z.status==200 and z.headers.get('x-teraflow-partai-multi-writer')=='laravel-rust'and data['kunci']==key,(z.status,data);id=P.ident(data);await delta(before,await P.counts(),3);snap=await state(id);assert len(snap['steps'])==3 and len(snap['audits'])==2 and snap['steps'][0]['berat_kg']==snap['steps'][1]['berat_kg'];await P.check_result(page,origin,id);await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-active-ticket.png'),full_page=True);assert not errors,errors;record('operator-add-two-fields-batch-save-detail-active',kind=k,mode=mode,width=width,three_rows_two_audits_one_ticket=True)
      except Exception:
       await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{k}-{mode}-{width}-failure.html').write_text(await page.content());raise
      finally:await ctx.close()
   finally:await browser.close()
async def ack_browser():
 from playwright.async_api import async_playwright,expect
 k='BERAS_PK';os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();original=rr._KLIEN.post
   try:
    key=await browser_prepare(page,origin,k,'react');doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts()
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic batch ACK loss')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('button[value="sementara"]').click()
    z=await pending.value;assert z.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await delta(before,await P.counts(),3);after=await P.counts();n=await P.numbers();assert await page.evaluate('window.__fixtureDocument')==doc
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    z=await pending.value;data=await z.json();assert z.status==200 and data['kunci']==key and await P.counts()==after and await P.numbers()==n;id=P.ident(data);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.screenshot(path=str(OUT/'multi-ack-recovered.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await P.check_result(page,origin,id);record('mobile-batch-ack-loss-ui-sync',kind=k,width=390,three_rows_two_audits_one_ticket=True,same_key=True)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()

async def old_queue_cutover():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def candidate_build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 for k,mode,width in [('GABAH_BASAH','native',390),('GABAH_KERING','react',1280),('BERAS_PK','react',390),('BROKEN_MASUK','native',1280),('BERAS_MASUK','react',1280)]:
  P.PATH=path(k);os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'cutover-old78-{k}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_multi_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release78-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='2858d77cbe74987f3a08b27e776047fabfaee7a0';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old78 did not start')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
    try:
     key=await browser_prepare(page,origin,k,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();protected=await P.outside();await ctx.set_offline(True);await page.locator('button[value="sementara"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;data=await z.json();assert z.status==200 and z.headers.get('x-teraflow-partai-multi-writer')=='laravel-rust'and data['kunci']==key,(z.status,data);id=P.ident(data);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await P.outside()==protected;await delta(before,await P.counts(),3);assert len((await state(id))['audits'])==2 and len((await state(id))['steps'])==3;await page.screenshot(path=str(OUT/f'cutover-{k}-{mode}-{width}.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await P.check_result(page,origin,id);record('exact78-variant-offline-same-tab-cutover',kind=k,mode=mode,width=width,same_origin_document_key=True,one_open_ticket_number_three_rows_two_audits=True,local_source_binary_not_extracted_image=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()

async def exclusions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  k='GABAH_KERING';p=await payload(c,k,aksi='selesai',jumlah_karung='3');z=await post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-multi-writer')is None,z.text;d=await V.raw(P.ident(z.json()));assert d['ticket']['status_tiket']=='SELESAI'and len(d['steps'])==3 and len(d['audits'])==3;record('direct-multi-finish-stays-native',kind=k)
  k='BROKEN_MASUK';p=await payload(c,k);z=await c.post(path(k),data=p);assert z.status_code==303 and z.headers.get('x-teraflow-partai-multi-writer')is None;id=int(z.headers['location'].split('?')[0].rsplit('/',1)[1]);d=await state(id);assert len(d['steps'])==3 and len(d['audits'])==2;record('without-queue-multi-stays-native',kind=k)

async def two_readings():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat()
  for k in KINDS:
   p,q=await payload(c,k,berat_kg=['2,5','2,5'],jumlah_karung='2'),await payload(c,k,berat_kg=['2,5','2,5'],jumlah_karung='2');os.environ[FLAG]='0';x=await post(c,k,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,k,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-multi-writer')=='laravel-rust';a,b=await state(P.ident(x.json())),await state(P.ident(y.json()));assert a==b and len(b['steps'])==2 and len(b['audits'])==2 and await keys(P.ident(y.json()))==[None,q['kunci']+'#0'];record('minimal-two-equal-readings-native-parity',kind=k,two_distinct_rows=True,canonical_audits=2)

async def main():
 try:
  await A.seed();await rr.mulai();assert rr._KEMAMPUAN.get('partai_create_multi_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='browser':await browser_flow()
  elif phase=='two-readings':await two_readings()
  elif phase=='exclusions':await exclusions()
  elif phase=='recovery':await ack_browser();await old_queue_cutover()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
