"""Synthetic queued Partai creation: canonical identity, numbering and old-queue recovery."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
import entry as B
import partai_append_entry as A
ROOT,OUT,C=B.ROOT,B.OUT,B.C
Session,rr,T=B.Session,B.rr,B.TimbanganTransaksi
FLAG='TERAFLOW_RUST_PARTAI_BUAT';PATH='/timbangan/partai/GABAH_BASAH/baru';ENDPOINT='/api/v1/partai/buat-sementara';results=[]
auth,headers,counts,fixture_server=A.auth,A.headers,A.counts,A.fixture_server
async def payload(c,**opts):
 z=await c.get(PATH+'?mode=native');assert z.status_code==200,z.text[:100]
 key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',z.text).group(1)
 return {'kunci':key,'supplier_id':'1','berat_kg':'12,345','jumlah_karung':'','aksi':'sementara',**opts}
async def post(c,p,**h):return await c.post(PATH,data=p,headers=headers(p,**h))
def ident(d):return int(d['tujuan'].split('?')[0].rsplit('/',1)[1])
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def state(id):
 d=await A.state(id)
 async with Session()as db:
  t=await db.get(T,id);assert t.arah=='MASUK' and t.cara_timbang=='PARTAI' and t.jenis_kode=='GABAH_BASAH' and t.status_tiket=='TERBUKA' and t.status_transaksi=='AKTIF' and t.supplier_id==1 and t.pelanggan_id is None and not t.jasa
  d['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah))for a in(await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
 return d
async def numbers():
 async with Session()as db:return json.loads(await db.scalar(text("SELECT coalesce(jsonb_agg(to_jsonb(n) ORDER BY awalan,tanggal,perangkat),'[]'::jsonb)::text FROM timbangan_nomor n")))
async def outside():
 d=await A.outside();d.pop('timbangan_nomor');return d
async def assert_delta(before,after):
 assert all(after[k]==before[k]+1 for k in ['timbangan_transaksi','timbangan_penimbangan','timbangan_muatan','timbangan_audit','proses_terpadu','timbangan_kiriman']),(before,after)
def resign(kw):
 from app.timbangan.partai_form.write.create import proof
 p=json.loads(kw['json']['payload']);kw['headers']=proof({'actor':p['actor'],'role':p['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  auth(c);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat()
  for opts in [{},{'berat_kg':'0,0005'},{'berat_kg':'123,4567','jumlah_karung':'3'},{'jumlah_karung':'0'}]:
   p,q=await payload(c,**opts),await payload(c,**opts);os.environ[FLAG]='0';x=await post(c,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-create-writer')=='laravel-rust',(x.status_code,x.text,y.status_code,y.text)
   a,b=await state(ident(x.json())),await state(ident(y.json()));assert a==b,(opts,a,b);assert x.json()['pesan']==y.json()['pesan'] and len(b['audits'])==1 and len(b['steps'])==1;record('native-rust-create-parity',input=opts,all_fields_cargo_step_audit_process_equal=True,answer_message_equal=True)
  for opts in [{'berat_kg':'0'},{'berat_kg':'-1'},{'berat_kg':'501'},{'berat_kg':'nan'},{'jumlah_karung':'-1'},{'jumlah_karung':'1,5'},{'jumlah_karung':'nan'},{'supplier_id':'999'}]:
   p=await payload(c,**opts);before=await counts();n=await numbers();z=await post(c,p);assert z.status_code==422 and await counts()==before and await numbers()==n,(opts,z.status_code,z.text);record('invalid-create-no-ticket-number-audit',input=opts,http=422)
  # Two independent forms were opened before either Save; identical details remain distinct intents.
  p,q=await payload(c),await payload(c);assert p['kunci']!=q['kunci'];before=await counts();zs=await asyncio.gather(post(c,p),post(c,q));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];ids=[ident(z.json())for z in zs];assert len(set(ids))==2
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(codes))==2 and all(x.startswith('MSK-')for x in codes);after=await counts();zs2=await asyncio.gather(post(c,p),post(c,q));assert all(x.status_code==200 and x.json()==y.json()for x,y in zip(zs2,zs))and await counts()==after;record('two-forms-before-save-distinct-official-numbers-replay-own-ticket',tickets=2,numbers=2,no_third_ticket=True)
  p=await payload(c);before=await counts();zs=await asyncio.gather(*(post(c,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];await assert_delta(before,await counts());id=ident(zs[0].json());snap=await state(id);after=await counts();assert (await post(c,{**p,'berat_kg':'13'})).status_code==409 and await counts()==after
  os.environ[FLAG]='0';z=await post(c,p);os.environ[FLAG]='1';assert z.status_code==200 and z.json()==zs[0].json()and await counts()==after
  f=ROOT/'tools'/f'create-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=zs[0].json())))
  try:
   proc=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_create_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release76-reader')});assert await proc.wait()==0
  finally:f.unlink(missing_ok=True)
  assert await counts()==after;record('parallel-identical-conflict-flag-exact76-replay',parallel=4,one_ticket_one_first_audit=True)
  p=await payload(c);original=rr._KLIEN.post
  async def lost(*args,**kw):
   z=await original(*args,**kw)
   if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK loss')
   return z
  rr._KLIEN.post=lost
  try:z=await post(c,p);assert z.status_code==503,z.text
  finally:rr._KLIEN.post=original
  after=await counts();n=await numbers();z=await post(c,p);assert z.status_code==200 and await counts()==after and await numbers()==n;record('committed-ack-loss-retry-no-new-number',initial_http=503,retry_http=200)
  p=await payload(c);before=await counts();n=await numbers()
  async with Session()as db:
   await db.execute(text("CREATE FUNCTION fixture_fail_create() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='SIMPAN_TIMBANG_1' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_create()'));await db.commit()
  try:z=await post(c,p);assert z.status_code==503 and await counts()==before and await numbers()==n,z.text
  finally:
   async with Session()as db:await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_create()'));await db.commit()
  assert (await post(c,p)).status_code==200;record('atomic-rollback-ticket-number-cargo-step-audit-process-receipt')
  for label in ['supplier','kind','config','access','day']:
   p=await payload(c);before=await counts();n=await numbers();original=rr._KLIEN.post
   sql,restore,expected={'supplier':("UPDATE suppliers SET status='nonaktif' WHERE id=1","UPDATE suppliers SET status='aktif' WHERE id=1",409),'kind':("UPDATE timbangan_jenis SET tara_tetap_kg=tara_tetap_kg+1 WHERE kode='GABAH_BASAH'","UPDATE timbangan_jenis SET tara_tetap_kg=tara_tetap_kg-1 WHERE kode='GABAH_BASAH'",409),'config':("INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_timbangan_kecil_kg','100')","DELETE FROM timbangan_config WHERE kunci='kapasitas_timbangan_kecil_kg'",409),'access':(f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'",403),'day':(None,None,409)}[label]
   async def stale(*args,**kw):
    if args[0]==ENDPOINT:
     if sql:
      async with Session()as db:await db.execute(text(sql));await db.commit()
     else:
      plan=json.loads(kw['json']['payload']);plan['series']['date']='2000-01-01';kw['json']['payload']=json.dumps(plan);resign(kw)
    return await original(*args,**kw)
   rr._KLIEN.post=stale
   try:z=await post(c,p);assert z.status_code==expected and await counts()==before and await numbers()==n,(label,z.status_code,z.text)
   finally:
    rr._KLIEN.post=original
    if restore:
     async with Session()as db:await db.execute(text(restore));await db.commit()
   record('stale-preflight-no-number-ticket',kind=label,http=expected)
  p=await payload(c);before=await counts();original=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]==ENDPOINT:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((4-len(raw)%4)%4)));claim['company_id']=C+1;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,p);assert z.status_code==403 and await counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('foreign-company-rejected',http=403)
  p=await payload(c);protected=await outside();assert (await post(c,p)).status_code==200 and await outside()==protected;record('populated-stock-orders-shared-receipts-unchanged',outside_tables=len(protected))
  # A stale counter must move beyond an already-issued code, exactly as Native allocation.
  async with Session()as db:
   code=await db.scalar(select(T.kode).order_by(T.id.desc()).limit(1));prefix=code.rsplit('-',1)[0]+'-';high=prefix+'900';await db.execute(text('UPDATE timbangan_transaksi SET kode=:high WHERE kode=:code'),{'high':high,'code':code});await db.execute(text("UPDATE timbangan_nomor SET n=1 WHERE awalan='MSK'"));await db.commit()
  p=await payload(c);z=await post(c,p);assert z.status_code==200,z.text
  async with Session()as db:assert (await db.get(T,ident(z.json()))).kode==prefix+'901'
  record('counter-behind-issued-code-advances',official_suffix=901)
  p=await payload(c);z=await c.post(PATH,data=p);assert z.status_code==303 and z.headers.get('x-teraflow-partai-create-writer')is None;record('without-queue-native',http=303)
  await transaction_tail(c)

async def transaction_tail(c):
 for opts in [{'aksi':'selesai','jumlah_karung':'3'},{'berat_kg':['10','20']},{'kunci':'legacy-synthetic-'+uuid.uuid4().hex}]:
  p=await payload(c,**opts);z=await post(c,p);assert z.status_code==(422 if opts.get('kunci','').startswith('legacy-') else 200) and z.headers.get('x-teraflow-partai-create-writer')is None,(opts,z.text);record('outside-create-slice-native',input=opts,http=z.status_code)
 # Native queued writes may commit after the read plan: replay its canonical receipt.
 p=await payload(c);original=rr._KLIEN.post;done=False
 async def native_queued(*args,**kw):
  nonlocal done
  if args[0]==ENDPOINT and not done:
   done=True;os.environ[FLAG]='0'
   try:z=await post(c,p);assert z.status_code==200,z.text
   finally:os.environ[FLAG]='1'
   resign(kw)
  return await original(*args,**kw)
 rr._KLIEN.post=native_queued
 try:z=await post(c,p);assert z.status_code==200,z.text
 finally:rr._KLIEN.post=original
 id=ident(z.json());assert len((await state(id))['audits'])==1;record('native-queued-race-receipt-no-second-ticket')
 # Plain Native has the same advisory lock but no queue receipt: reject stale plan, then use its comparator.
 p=await payload(c);original=rr._KLIEN.post;done=False
 async def native_plain(*args,**kw):
  nonlocal done
  if args[0]==ENDPOINT and not done:done=True;z=await c.post(PATH,data=p);assert z.status_code==303;resign(kw)
  return await original(*args,**kw)
 rr._KLIEN.post=native_plain
 try:z=await post(c,p);assert z.status_code==409,z.text
 finally:rr._KLIEN.post=original
 before=await counts();z=await post(c,p);assert z.status_code==200 and await counts()=={**before,'timbangan_kiriman':before['timbangan_kiriman']+1},z.text;record('native-plain-race-stale-then-canonical-replay',one_first_audit=True)
async def browser_prepare(page,origin,mode):
 from playwright.async_api import expect
 await page.goto(origin+'/timbangan/pilih/MASUK?partai=1');await page.locator('a[href^="'+PATH+'"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
 await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react' else 0)
 if mode=='react':await page.locator('#inbound-supplier').fill('Pemasok sintetis');await page.get_by_role('option',name='Pemasok sintetis',exact=False).click()
 else:await page.locator('select[name="supplier_id"]').select_option('1')
 await page.locator('[name="berat_kg"]').fill('12,345');await page.locator('[name="jumlah_karung"]').fill('');return await page.locator('[name="kunci"]').input_value()
async def check_result(page,origin,id):
 from playwright.async_api import expect
 await page.wait_for_url('**/timbangan/partai/'+str(id)+'?ok=*');await expect(page.get_by_role('link',name='Detail tiket',exact=True)).to_be_visible();await page.get_by_role('link',name='Detail tiket',exact=True).click();await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible()
 await page.goto(origin+'/timbangan/tiket?tab=partai');await expect(page.locator(f'a[href="/timbangan/partai/{id}"],a[href^="/timbangan/partai/{id}?"]')).to_have_count(1)
async def browser_flow():
 from playwright.async_api import async_playwright,expect
 profiles=[]
 async with fixture_server()as origin,httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  auth(c)
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
     os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     try:
      key=await browser_prepare(page,origin,mode);before=await counts();await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-create-form.png'),full_page=True)
      async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('button[value="sementara"]').click()
      z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-partai-create-writer')=='laravel-rust',(z.status,await z.text());data=await z.json();assert data['kunci']==key;id=ident(data);await assert_delta(before,await counts());snap=await state(id);assert len(snap['steps'])==len(snap['audits'])==1
      await check_result(page,origin,id);await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-active-ticket.png'),full_page=True);assert not errors,errors;profiles.append(dict(mode=mode,width=width,key_preserved=True,one_open_ticket_one_audit=True));record('operator-create-temporary-detail-active',profile=profiles[-1])
     except Exception:
      await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content());raise
     finally:await ctx.close()
    if C==41:
     os.environ['TERAFLOW_REACT_PARTAI_FORM']='0';ctx=await browser.new_context(viewport={'width':390,'height':844},java_script_enabled=False);await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
     try:
      await page.goto(origin+PATH+'?mode=native');await page.locator('select[name="supplier_id"]').select_option('1');await page.locator('[name="berat_kg"]').fill('12,345')
      async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('button[value="sementara"]').click()
      z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-partai-create-writer')is None;await page.wait_for_url(re.compile(re.escape(origin+'/timbangan/partai/')+r'\d+\?ok=.*'));id=int(page.url.split('?')[0].rsplit('/',1)[1]);assert len((await state(id))['audits'])==1;record('without-js-native-browser',width=390)
     finally:await ctx.close()
   finally:await browser.close()
async def ack_browser():
 from playwright.async_api import async_playwright,expect
 os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'
 async with fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();original=rr._KLIEN.post
   try:
    key=await browser_prepare(page,origin,'react');doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts()
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK loss')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('button[value="sementara"]').click()
    z=await pending.value;assert z.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await assert_delta(before,await counts());after=await counts();n=await numbers();assert await page.evaluate('window.__fixtureDocument')==doc
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    z=await pending.value;data=await z.json();assert z.status==200 and data['kunci']==key and await counts()==after and await numbers()==n;id=ident(data);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.screenshot(path=str(OUT/'create-ack-recovered.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await check_result(page,origin,id);record('mobile-create-ack-loss-ui-sync',width=390,one_ticket_one_number_one_audit=True,same_key=True)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()
async def old_queue_cutover():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def candidate_build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 for mode,width in [('native',390),('react',1280)]:
  os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'cutover-old76-{mode}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_create_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release76-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='87c3fbad84bdb685a6c239ce014b44a5586f6510';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old76 did not start')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
    try:
     key=await browser_prepare(page,origin,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();protected=await outside();await ctx.set_offline(True);await page.locator('button[value="sementara"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;data=await z.json();assert z.status==200 and z.headers.get('x-teraflow-partai-create-writer')=='laravel-rust'and data['kunci']==key,(z.status,data);id=ident(data);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await outside()==protected;await assert_delta(before,await counts());assert len((await state(id))['audits'])==1;await page.screenshot(path=str(OUT/f'cutover-{mode}-{width}-same-tab.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await check_result(page,origin,id);record('exact76-offline-create-same-tab-cutover',mode=mode,width=width,same_origin_document_key=True,one_open_ticket_number_audit=True,local_source_binary_not_extracted_image=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()

async def delta_number_message():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  auth(c);stamp=(B.sekarang().replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(minutes=1)).isoformat()
  async with Session()as db:await db.execute(text("INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_timbangan_kecil_kg','2000')"));await db.commit()
  for weight in ['12,345','1999,1237','0,0005']:
   p,q=await payload(c,berat_kg=weight),await payload(c,berat_kg=weight);os.environ[FLAG]='0';x=await post(c,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200,(x.text,y.text);assert x.json()['pesan']==y.json()['pesan'] and (await state(ident(x.json())))==(await state(ident(y.json())));record('final-delta-message-native-parity',weight=weight,operator_previous_day=True)
  async with Session()as db:await db.execute(text("DELETE FROM timbangan_config WHERE kunci='kapasitas_timbangan_kecil_kg'"));await db.commit()
  p,q=await payload(c),await payload(c);zs=await asyncio.gather(post(c,p),post(c,q));assert all(z.status_code==200 for z in zs);ids=[ident(z.json())for z in zs]
  async with Session()as db:
   codes=[(await db.get(T,i)).kode for i in ids];prefix=codes[0].rsplit('-',1)[0]+'-'
   for i,n in zip(ids,[999,1000]):await db.execute(text('UPDATE timbangan_transaksi SET kode=:code WHERE id=:id'),{'code':prefix+str(n),'id':i})
   await db.execute(text("UPDATE timbangan_nomor SET n=1 WHERE awalan='MSK'"));await db.commit()
  p,q=await payload(c),await payload(c);zs=await asyncio.gather(post(c,p),post(c,q));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs]
  async with Session()as db:codes=[(await db.get(T,ident(z.json()))).kode for z in zs]
  assert set(codes)=={prefix+'1001',prefix+'1002'};after=await counts();n=await numbers();replies=await asyncio.gather(post(c,p),post(c,q));assert all(x.status_code==200 and x.json()==y.json()for x,y in zip(replies,zs))and await counts()==after and await numbers()==n;record('numeric-watermark-beyond999-two-intents-replay',official_suffixes=[1001,1002])
  os.environ[FLAG]='0';p=await payload(c);z=await post(c,p);os.environ[FLAG]='1';assert z.status_code==200
  async with Session()as db:assert (await db.get(T,ident(z.json()))).kode==prefix+'1003'
  record('native-rollback-number-next-after-rust1002',official_suffix=1003)

async def main():
 try:
  await A.seed();await rr.mulai();assert rr._KEMAMPUAN.get('partai_create_save_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='browser':await browser_flow()
  elif phase=='recovery':await ack_browser();await old_queue_cutover()
  elif phase=='number-message':await delta_number_message()
  elif phase=='tail':
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:auth(c);await transaction_tail(c)
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
