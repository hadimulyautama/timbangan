"""Queued grouped append and append+finalize on existing incoming Partai tickets."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
import partai_external_entry as E
import partai_append_entry as A
import partai_create_entry as P
import partai_variants_entry as V
B,ROOT,OUT,C=E.B,E.ROOT,E.OUT,E.C
Session,rr,T=E.Session,E.rr,E.T
KINDS=('GABAH_BASAH','GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK',*E.KINDS)
INITIAL_STAMP=(B.sekarang()-timedelta(minutes=10)).isoformat()
FLAG='TERAFLOW_RUST_PARTAI_BATCH_LANJUT';ENDPOINTS=('/api/v1/partai/tambah-sementara','/api/v1/partai/tambah-selesai');results=[]
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def ticket(c,k):
 p=await E.payload(c,k,aksi='sementara',jumlah_karung='3');z=await E.post(c,k,p,**{'x-timbangan-waktu':INITIAL_STAMP});assert z.status_code==200,z.text
 return P.ident(z.json())
async def payload(c,id,finish=False,**opts):return await A.payload(c,id,**{'berat_kg':['12,345','12,345','7,5'],'jumlah_karung':'4','aksi':'selesai'if finish else'sementara',**opts})
async def post(c,id,p,**kw):return await A.post(c,id,p,**kw)
async def state(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None)
 async with Session()as db:
  t=await db.get(T,id);assert t.arah=='MASUK'and t.cara_timbang=='PARTAI'and not t.jasa and t.supplier_id==1 and t.pelanggan_id is None and t.pengiriman_pk_id is None
  d['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah))for a in(await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
 return d
async def delta(before,after,n,finish):
 for table,amount in {'timbangan_transaksi':0,'timbangan_muatan':0,'timbangan_penimbangan':n,'timbangan_audit':1+finish,'proses_terpadu':0,'timbangan_kiriman':1}.items():assert after[table]==before[table]+amount,(table,before,after)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);stamp=(B.sekarang()-timedelta(minutes=5)).isoformat()
  for k in KINDS:
   for finish in [False,True]:
    for weights in [['3','3'],['12,345','0,0005','0,0005'],['0,0005','','123,4567'],['400','400','400'],['1','2','3']]:
     a,b=await ticket(c,k),await ticket(c,k);p,q=await payload(c,a,finish,berat_kg=weights),await payload(c,b,finish,berat_kg=weights);os.environ[FLAG]='0';x=await post(c,a,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,b,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-batch-writer')=='laravel-rust',(k,finish,x.text,y.text)
     l,r=await state(a),await state(b);assert l==r,(k,finish,weights,l,r);n=len([w for w in weights if w.strip()]);assert len(r['steps'])==3+n and len(r['audits'])==3+finish and x.json()['pesan']==y.json()['pesan'];record('native-rust-grouped-continue-parity',kind=k,finish=finish,weights=weights,rows_added=n)
    id=await ticket(c,k)
    for weights in [['1','0'],['1','-1'],['1','501'],['1','nan']]:
     p=await payload(c,id,finish,berat_kg=weights);before=await P.counts();n=await P.numbers();z=await post(c,id,p);assert z.status_code==422 and await P.counts()==before and await P.numbers()==n,(k,weights,z.text);record('invalid-batch-reading-no-partial-write',kind=k,finish=finish,weights=weights)
    p=await payload(c,id,finish);before=await P.counts();zs=await asyncio.gather(*(post(c,id,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];await delta(before,await P.counts(),3,finish);d=await V.raw(id);n=await P.numbers();before=await P.counts();assert (await post(c,id,{**p,'berat_kg':['12,345','12,345','8']})).status_code==409 and await V.raw(id)==d and await P.counts()==before and await P.numbers()==n;record('identical-batch-parallel-one-grouped-audit',kind=k,finish=finish,parallel=4)
    id=await ticket(c,k);p=await payload(c,id,finish);original=rr._KLIEN.post
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]in ENDPOINTS:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic grouped committed ACK lost')
     return z
    rr._KLIEN.post=lost
    try:z=await post(c,id,p);assert z.status_code==503,z.text
    finally:rr._KLIEN.post=original
    before=await P.counts();d=await V.raw(id);n=await P.numbers();z=await post(c,id,p);assert z.status_code==200 and await P.counts()==before and await V.raw(id)==d and await P.numbers()==n;record('batch-ack-lost-retry-same-ticket',kind=k,finish=finish)
    if C==41 and k in (KINDS[0],KINDS[-1]):
     f=ROOT/'tools'/f'batch-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=z.json())))
     try:
      child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_batch_continue_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release81-reader')});assert await child.wait()==0
     finally:f.unlink(missing_ok=True)
     assert await P.counts()==before;record('exact81-read-replay-grouped-receipt',kind=k,finish=finish)
    for fault in ['last_row','group_audit']:
     id=await ticket(c,k);p=await payload(c,id,finish);before=await P.counts();d=await V.raw(id);n=await P.numbers();table,condition=('timbangan_penimbangan',"NEW.kunci_baris LIKE '%#2'")if fault=='last_row'else('timbangan_audit',"NEW.aksi='TAMBAH_PENIMBANGAN'")
     async with Session()as db:
      await db.execute(text(f"CREATE FUNCTION fixture_fail_batch() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF {condition} THEN RAISE EXCEPTION 'synthetic batch rollback'; END IF; RETURN NEW; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_fail BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_fail_batch()'));await db.commit()
     try:z=await post(c,id,p);assert z.status_code==503 and await P.counts()==before and await V.raw(id)==d and await P.numbers()==n,(fault,z.text)
     finally:
      async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_fail_batch()'));await db.commit()
     assert (await post(c,id,p)).status_code==200;record('batch-whole-unit-rollback',kind=k,finish=finish,point=fault)
    id=await ticket(c,k);p=await payload(c,id,finish);protected=await P.outside();assert(await post(c,id,p)).status_code==200 and await P.outside()==protected;record('batch-stock-order-shared-receipt-unchanged',kind=k,finish=finish,outside_tables=len(protected))
   # Two independent intentions with equal weights remain two batches on one ticket.
   id=await ticket(c,k);p,q=await payload(c,id,False,berat_kg=['3','3']),await payload(c,id,False,berat_kg=['3','3']);before=await P.counts();zs=await asyncio.gather(post(c,id,p),post(c,id,q));assert all(z.status_code in(200,409)for z in zs)
   for z,pay in zip(zs,[p,q]):
    if z.status_code==409:assert(await post(c,id,pay)).status_code==200
   d=await V.raw(id);assert len(d['steps'])==7 and len(d['audits'])==4;after=await P.counts();assert all(z.status_code==200 for z in await asyncio.gather(post(c,id,p),post(c,id,q)))and await P.counts()==after;record('distinct-equal-batch-intents-not-merged',kind=k,rows=7)
   id=await ticket(c,k);p=await payload(c,id);q=await payload(c,id,True,berat_kg='');zs=await asyncio.gather(post(c,id,p),post(c,id,q));assert all(z.status_code in(200,409)for z in zs)
   if zs[1].status_code==409:assert(await post(c,id,q)).status_code==200
   if zs[0].status_code==409:assert(await post(c,id,p)).status_code==422
   d=await V.raw(id);assert d['ticket']['status_tiket']=='SELESAI'and len(d['steps'])in(3,6)and len(d['audits'])==(3 if len(d['steps'])==3 else 4);record('batch-add-versus-close-race',kind=k,rows=len(d['steps']))
  # Backend recomputes company/access guards, not only the UI scope.
  id=await ticket(c,KINDS[-1]);p=await payload(c,id,True);before=await P.counts();original=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]in ENDPOINTS:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((4-len(raw)%4)%4)));claim['company_id']=C+1;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,id,p);assert z.status_code==403 and await P.counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('batch-foreign-company-rejected',http=403)
UI_KINDS=(KINDS[0],*E.KINDS[:2],*E.KINDS[-2:])
async def prepare_existing(page,origin,id,mode,weights=('12,345','12,345','7,5')):
 from playwright.async_api import expect
 async with Session()as db:code=(await db.get(T,id)).kode
 await page.goto(origin+'/timbangan/tiket?tab=partai');await page.locator('[name="q"]').fill(code);await page.get_by_role('button',name='Cari',exact=True).click();await page.locator(f'a[href="/timbangan/partai/{id}"],a[href^="/timbangan/partai/{id}?"]').click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
 await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0)
 for _ in weights[1:]:await page.locator('#tambah-berat').click()
 fields=page.locator('[name="berat_kg"]');assert await fields.count()==len(weights)
 for i,v in enumerate(weights):await fields.nth(i).fill(v)
 await page.locator('[name="jumlah_karung"]').fill(os.getenv('UI_KARUNG','4'));return await page.locator('[name="kunci"]').input_value()
async def check_ui(page,origin,id,finish):await(E.check_result if finish else P.check_result)(page,origin,id)
async def browser_flow():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin,httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for _ in range(int(os.getenv('UI_PRELOAD','0'))):await ticket(c,KINDS[0])
    index=0;skip=int(os.getenv('UI_SKIP','0'))
    for k in UI_KINDS:
     for finish in [False,True]:
      for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
       index+=1
       if index<=skip:continue
       os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';id=await ticket(c,k);ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
       try:
        key=await prepare_existing(page,origin,id,mode);before=await P.counts();numbers=await P.numbers();await page.screenshot(path=str(OUT/f'{k}-{finish}-{mode}-{width}-form.png'),full_page=True)
        async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/partai/{id}')as pending:await page.locator('button[value="'+('selesai'if finish else'sementara')+'"]').click()
        z=await pending.value;data=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-partai-batch-writer')=='laravel-rust'and P.ident(data)==id;await delta(before,await P.counts(),3,finish);assert await P.numbers()==numbers;d=await V.raw(id);assert len(d['steps'])==6 and len(d['audits'])==3+finish;await check_ui(page,origin,id,finish);await page.screenshot(path=str(OUT/f'{k}-{finish}-{mode}-{width}-result.png'),full_page=True);assert not errors,errors;record('operator-active-batch-detail-result',kind=k,finish=finish,mode=mode,width=width,one_ticket_six_rows=True)
       except Exception:
        await page.screenshot(path=str(OUT/f'{k}-{finish}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{k}-{finish}-{mode}-{width}-failure.html').write_text(await page.content());raise
       finally:await ctx.close()
   finally:await browser.close()
async def ack_browser():
 from playwright.async_api import async_playwright,expect
 k=KINDS[-1];os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'
 async with A.fixture_server()as origin,httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);id=await ticket(c,k)
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());original=rr._KLIEN.post
   try:
    key=await prepare_existing(page,origin,id,'react');doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts()
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]in ENDPOINTS:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic batch committed ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/partai/{id}')as pending:await page.locator('button[value="selesai"]').click()
    z=await pending.value;assert z.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await delta(before,await P.counts(),3,True);after=await P.counts();n=await P.numbers();assert await page.evaluate('window.__fixtureDocument')==doc
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/partai/{id}')as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    z=await pending.value;data=await E.saved_answer(key);assert z.status==200 and P.ident(data)==id and await P.counts()==after and await P.numbers()==n;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.screenshot(path=str(OUT/'ack-recovered.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await check_ui(page,origin,id,True);record('mobile-batch-ACK-recovery-ui',width=390,kind=k)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()
async def old_queue_cutover():
 from playwright.async_api import async_playwright
 import uvicorn
 async def build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 for k,finish,mode,width in [(KINDS[0],False,'native',390),(KINDS[-1],True,'react',390),(KINDS[-2],False,'native',1280),(KINDS[2],True,'react',1280)]:
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:A.auth(c);id=await ticket(c,k)
  os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'old81-{k}-{finish}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_batch_continue_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release81-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='0975e1bcfc567cc91b2e236542480fdfe5b001b4';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old81 did not start')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     key=await prepare_existing(page,origin,id,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();n=await P.numbers();await ctx.set_offline(True);await page.locator('button[value="'+('selesai'if finish else'sementara')+'"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert(await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/partai/{id}')as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;data=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-partai-batch-writer')=='laravel-rust'and P.ident(data)==id;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await P.numbers()==n;await delta(before,await P.counts(),3,finish);await page.screenshot(path=str(OUT/f'cutover-{k}-{finish}-{mode}-{width}.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await check_ui(page,origin,id,finish);record('exact81-old-batch-same-tab-cutover',kind=k,finish=finish,mode=mode,width=width,same_document_key_origin=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()

def refresh_proof(kw):
 from app.timbangan.partai_form.write.writer import proof as append_proof
 from app.timbangan.partai_form.write.add_finish import proof as final_proof
 p=json.loads(kw['json']['payload']);fn=final_proof if p['action']=='add_finish'else append_proof
 kw['headers']=fn({'actor':p['actor'],'role':p['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})

async def gates_and_snapshot():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for finish in ([True]if os.getenv('GATE_RESUME')else[False,True]):
   for gate in ([]if os.getenv('GATE_RESUME')else['capability','flag']):
    id=await ticket(c,KINDS[-1]);p=await payload(c,id,finish);caps=dict(rr._KEMAMPUAN);original=rr._KLIEN.post;calls=[]
    async def spy(*args,**kw):
     if args[0]in ENDPOINTS:calls.append(args[0])
     return await original(*args,**kw)
    rr._KLIEN.post=spy
    if gate=='capability':rr._KEMAMPUAN.pop('partai_existing_batch_v1')
    else:os.environ[FLAG]='0'
    try:z=await post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-batch-writer')is None and not calls,z.text
    finally:rr._KLIEN.post=original;rr._KEMAMPUAN=caps;os.environ[FLAG]='1'
    record('batch-old-capability-flag-native-before-dispatch',finish=finish,gate=gate)
   id=await ticket(c,KINDS[-1]);p=await payload(c,id,finish,berat_kg='20');os.environ[FLAG]='0'
   try:z=await post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-batch-writer')is None and z.headers.get('x-teraflow-partai-add-finish-writer'if finish else'x-teraflow-partai-writer')=='laravel-rust',z.text
   finally:os.environ[FLAG]='1'
   record('single-reading-writer-independent-of-batch-flag',finish=finish)
   for qty in ['','0','-1','1,5','nan']:
    a,b=await ticket(c,KINDS[-1]),await ticket(c,KINDS[-1]);p,q=await payload(c,a,finish,jumlah_karung=qty),await payload(c,b,finish,jumlah_karung=qty);stamp=(B.sekarang()-timedelta(minutes=5)).isoformat();os.environ[FLAG]='0';x=await post(c,a,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,b,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code,(qty,x.text,y.text)
    if x.status_code==200:assert await state(a)==await state(b)
    else:assert x.status_code==422 and len((await V.raw(a))['steps'])==len((await V.raw(b))['steps'])==3
    record('batch-karung-native-parity',finish=finish,karung=qty,http=x.status_code)
   # New Rust receipt can be replayed safely via Native when the batch flag is off.
   id=await ticket(c,KINDS[0]);p=await payload(c,id,finish);z=await post(c,id,p);assert z.status_code==200;d=await V.raw(id);before=await P.counts();os.environ[FLAG]='0'
   try:retry=await post(c,id,p);assert retry.status_code==200 and retry.json()==z.json()and await V.raw(id)==d and await P.counts()==before
   finally:os.environ[FLAG]='1'
   record('batch-flag-off-existing-receipt-read-replay',finish=finish)
   # The backend checks its own cutover flag after preflight, without creating a receipt on rejection.
   id=await ticket(c,KINDS[0]);p=await payload(c,id,finish);before=await P.counts();d=await V.raw(id);await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1';z=await post(c,id,p);assert z.status_code==409 and await V.raw(id)==d and await P.counts()==before,z.text;await rr.tutup();await rr.mulai();assert(await post(c,id,p)).status_code==200
   record('backend-batch-flag-off-no-new-unit',finish=finish)
   # No queue continues to use the untouched Native branch.
   id=await ticket(c,KINDS[-1]);p=await payload(c,id,finish);z=await c.post(f'/timbangan/partai/{id}',data=p);assert z.status_code==303 and z.headers.get('x-teraflow-partai-batch-writer')is None;record('no-queue-batch-stays-native',finish=finish)
  # Ticket snapshots remain authoritative after master name/shape/active changes.
  stamp=(B.sekarang()-timedelta(minutes=5)).isoformat()
  for k in E.KINDS[-2:]:
   a,b=await ticket(c,k),await ticket(c,k);p,q=await payload(c,a,True),await payload(c,b,True)
   key='jenis_hasil_samping:'+k.removesuffix('_MASUK').lower()
   async with Session()as db:original_master=await db.scalar(text('SELECT nilai FROM setelan_pabrik WHERE kunci=:k'),{'k':key});await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'k':key,'v':json.dumps({**json.loads(original_master),'aktif':False,'nama':'Nama sintetis diganti','bentuk':'curah'if json.loads(original_master)['bentuk']=='karung'else'karung'})});await db.commit()
   try:
    os.environ[FLAG]='0';x=await post(c,a,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,b,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and await state(a)==await state(b),(x.text,y.text)
   finally:
    async with Session()as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'k':key,'v':original_master});await db.commit()
   record('old-ticket-rule-snapshot-survives-master-change',kind=k)
  # Metadata in the existing cargo follows the Native replacement behavior too.
  a,b=await ticket(c,KINDS[-1]),await ticket(c,KINDS[-1])
  async with Session()as db:await db.execute(text("UPDATE timbangan_muatan SET nomor_acuan='REF-SINTETIS',catatan='Metadata sintetis' WHERE transaksi_id IN (:a,:b)"),{'a':a,'b':b});await db.commit()
  p,q=await payload(c,a,True),await payload(c,b,True);os.environ[FLAG]='0';x=await post(c,a,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,b,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and await state(a)==await state(b);record('existing-cargo-metadata-native-parity')
  # A legacy ticket without a frozen rule retains Native finalization before dispatch.
  id=await ticket(c,KINDS[0])
  async with Session()as db:await db.execute(text('UPDATE timbangan_transaksi SET aturan_snapshot=NULL WHERE id=:id'),{'id':id});await db.commit()
  p=await payload(c,id,True);z=await post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-batch-writer')is None;record('legacy-ticket-without-rule-final-stays-native')
  # Wrong queue actor is rejected; no replacement key or new ticket is invented.
  id=await ticket(c,KINDS[-1]);p=await payload(c,id,True);before=await P.counts();z=await post(c,id,p,**{'x-timbangan-akun':'102'});assert z.status_code==403 and await P.counts()==before;record('batch-wrong-queue-actor-rejected',http=403)
  await native_races()

def domain_state(data):
 data=json.loads(json.dumps(data))
 for cargo in data['cargo']:cargo.pop('id',None)
 return data
async def native_races():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for finish in [False,True]:
   for mode in ['queued','plain']:
    if os.getenv('RACE_RESUME')and not finish and mode=='queued':continue
    id=await ticket(c,KINDS[-1]);p=await payload(c,id,finish);original=rr._KLIEN.post;done=False
    async def race(*args,**kw):
     nonlocal done
     if args[0]in ENDPOINTS and not done:
      done=True
      if mode=='queued':
       os.environ[FLAG]='0'
       try:native=await post(c,id,p);assert native.status_code==200,native.text
       finally:os.environ[FLAG]='1'
      else:native=await c.post(f'/timbangan/partai/{id}',data=p);assert native.status_code==303,native.text
      refresh_proof(kw)
     return await original(*args,**kw)
    rr._KLIEN.post=race
    try:z=await post(c,id,p);assert z.status_code==(200 if mode=='queued'else 409),z.text
    finally:rr._KLIEN.post=original
    d=await V.raw(id);assert len(d['steps'])==6 and len(d['audits'])==3+finish
    before=await P.counts();retry=await post(c,id,p);after=await V.raw(id);assert retry.status_code==(422 if finish and mode=='plain'else 200),(retry.status_code,retry.text)
    assert (domain_state(after)==domain_state(d)if mode=='plain'and not finish else after==d),[k for k in d if d[k]!=after[k]]
    expected={**before,'timbangan_kiriman':before['timbangan_kiriman']+(1 if mode=='plain'and not finish else 0)};assert await P.counts()==expected
    record('batch-Native-wins-after-preflight',finish=finish,mode=mode,retry_http=retry.status_code)

  # Native itself replaces identical cargo rows before its plain retry comparator; do not change that compatibility path.
  id=await ticket(c,KINDS[-1]);p=await payload(c,id);z=await c.post(f'/timbangan/partai/{id}',data=p);assert z.status_code==303;before=await V.raw(id);os.environ[FLAG]='0'
  try:z=await post(c,id,p);assert z.status_code==200,z.text
  finally:os.environ[FLAG]='1'
  after=await V.raw(id);assert domain_state(after)==domain_state(before)and after['cargo'][0]['id']!=before['cargo'][0]['id']
  record('Native-plain-retry-control-only-cargo-surrogate-changes',same_ticket_readings_audits_values=True)

async def legacy_one_reading():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);stamp=(B.sekarang()-timedelta(minutes=5)).isoformat()
  for k in [KINDS[0],KINDS[-1]]:
   for finish in [False,True]:
    ids=[]
    for _ in range(2):
     p=await E.payload(c,k,aksi='sementara',berat_kg='12,345',jumlah_karung='3');z=await E.post(c,k,p,**{'x-timbangan-waktu':INITIAL_STAMP});assert z.status_code==200;ids.append(P.ident(z.json()))
    a,b=ids;p,q=await payload(c,a,finish,berat_kg=['12,345','12,345'],jumlah_karung='1'),await payload(c,b,finish,berat_kg=['12,345','12,345'],jumlah_karung='1');numbers=await P.numbers();os.environ[FLAG]='0';x=await post(c,a,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,b,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-batch-writer')=='laravel-rust'and await state(a)==await state(b)and await P.numbers()==numbers
    d=await V.raw(b);assert len(d['steps'])==3 and len(d['audits'])==2+finish and [row['kunci_baris']for row in d['steps']]==[None,q['kunci']+'#0',q['kunci']+'#1'];record('one-reading-old-ticket-batch-native-parity',kind=k,finish=finish,karung=1)

async def main():
 try:
  await A.seed();await E.seed_external();await rr.mulai();assert rr._KEMAMPUAN.get('partai_existing_batch_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='legacy-one':await legacy_one_reading()
  elif phase=='races':await native_races()
  elif phase=='browser':await browser_flow()
  elif phase=='recovery':await ack_browser();await old_queue_cutover()
  elif phase=='flags':await gates_and_snapshot()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
