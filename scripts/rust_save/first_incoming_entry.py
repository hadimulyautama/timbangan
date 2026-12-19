"""Queued first regular incoming weigh, stored vehicle/driver/supplier only."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
from zoneinfo import ZoneInfo
import httpx
from sqlalchemy import text,select
import partai_external_entry as E
import partai_append_entry as A
import partai_create_entry as P
import partai_variants_entry as V
B,ROOT,OUT,C=E.B,E.ROOT,E.OUT,E.C
Session,rr,T=E.Session,E.rr,E.T
KINDS=('GABAH_BASAH','GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK');FLAG='TERAFLOW_RUST_TIMBANG_PERTAMA_MASUK';ENDPOINT='/api/v1/barang-masuk/simpan-pertama';results=[]
STAMP=(B.sekarang()-timedelta(minutes=1)).astimezone(ZoneInfo('Asia/Jakarta')).strftime('%Y-%m-%dT%H:%M')
def path(k):return f'/timbangan/timbang/{k}'
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def payload(c,k,**opts):
 z=await c.get(path(k)+'?mode=native');assert z.status_code==200,z.text[:120];key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',z.text).group(1)
 return {**dict(kunci=key,berat_kg='15000',supplier_id='1',nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis',nomor_acuan='NOTA-SINTETIS',jumlah_karung='200',tara_per_karung_kg='0,25',berat_acuan_kg='9900',tara_lain_kg='0',waktu=STAMP,catatan='Catatan sintetis'),**opts}
async def post(c,k,p,**h):return await c.post(path(k),data=p,headers=A.headers(p,**h))
async def state(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None)
 async with Session()as db:
  t=await db.get(T,id);assert t.jenis_kode in KINDS and t.arah=='MASUK'and t.cara_timbang=='DUA_KALI'and not t.jasa and t.supplier_id==1 and t.pelanggan_id is None and t.kendaraan_id==920 and t.nomor_polisi=='W 123 UJ'and t.nama_sopir=='Sopir sintetis'
  d['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah))for a in(await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
 return d
async def delta(before,after):
 for table,amount in {'timbangan_transaksi':1,'timbangan_muatan':1,'timbangan_penimbangan':0,'timbangan_audit':1,'proses_terpadu':1,'timbangan_kiriman':1}.items():assert after[table]==before[table]+amount,(table,before,after)
def refresh_proof(kw):
 from app.timbangan.barang_masuk.write.first import proof
 p=json.loads(kw['json']['payload']);kw['headers']=proof({'actor':p['actor'],'role':p['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for k in KINDS:
   for opts in [{},{'berat_kg':'123,4567','jumlah_karung':'3'},{'berat_kg':'0,0005','jumlah_karung':''},{'jumlah_karung':'0','tara_lain_kg':'2,5'},{'nomor_acuan':'','catatan':''}]:
    if C==41 and k==KINDS[0]and (os.getenv('API_RESUME')=='2'or(os.getenv('API_RESUME')=='1'and not opts)):continue
    p,q=await payload(c,k,**opts),await payload(c,k,**opts);os.environ[FLAG]='0';x=await post(c,k,p);os.environ[FLAG]='1';y=await post(c,k,q);assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-first-incoming-writer')=='laravel-rust',(k,opts,x.text,y.text)
    a,b=await state(P.ident(x.json())),await state(P.ident(y.json()));assert a==b and b['status_tiket']=='TERBUKA'and len(b['steps'])==0 and len(b['audits'])==1 and x.json()['pesan']==y.json()['pesan']=='Timbang pertama tersimpan.',(k,opts,a,b);record('first-native-rust-full-parity',kind=k,input=opts)
   for opts in [{'berat_kg':'0'},{'berat_kg':'-1'},{'berat_kg':'1000001'},{'berat_kg':'nan'},{'jumlah_karung':'1,5'},{'jumlah_karung':'-1'}]:
    if C==41 and k==KINDS[0]and os.getenv('API_RESUME')=='2'and opts in [{'berat_kg':'0'},{'berat_kg':'-1'},{'berat_kg':'1000001'}]:continue
    p=await payload(c,k,**opts);before=await P.counts();n=await P.numbers();os.environ[FLAG]='0';x=await post(c,k,p);os.environ[FLAG]='1';z=await post(c,k,p);assert z.status_code==x.status_code and z.status_code in(422,303)and await P.counts()==before and await P.numbers()==n,(k,opts,x.status_code,x.text,z.status_code,z.text);record('first-invalid-no-ticket-number',kind=k,input=opts,http=z.status_code,native_status_equal=True)
   p=await payload(c,k);before=await P.counts();zs=await asyncio.gather(*(post(c,k,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];await delta(before,await P.counts());id=P.ident(zs[0].json());d=await V.raw(id);before=await P.counts();n=await P.numbers();assert(await post(c,k,{**p,'berat_kg':'14000'})).status_code==409 and await P.counts()==before and await P.numbers()==n and await V.raw(id)==d;record('first-identical-parallel-one-ticket-audit',kind=k,parallel=4)
   p,q=await payload(c,k),await payload(c,k);zs=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 for z in zs)and P.ident(zs[0].json())!=P.ident(zs[1].json());before=await P.counts();n=await P.numbers();retry=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 and z.json()==old.json()for z,old in zip(retry,zs))and await P.counts()==before and await P.numbers()==n;record('first-two-forms-same-vehicle-distinct-intents',kind=k,two_official_numbers=True)
   p=await payload(c,k);original=rr._KLIEN.post
   async def lost(*args,**kw):
    z=await original(*args,**kw)
    if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic first committed ACK lost')
    return z
   rr._KLIEN.post=lost
   try:z=await post(c,k,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=original
   before=await P.counts();n=await P.numbers();z=await post(c,k,p);assert z.status_code==200 and await P.counts()==before and await P.numbers()==n;record('first-ACK-lost-replay',kind=k)
   id=P.ident(z.json());f=ROOT/'tools'/f'first-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,path=path(k),payload=p,answer=z.json())))
   try:
    child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/first_incoming_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release82-reader')});assert await child.wait()==0
   finally:f.unlink(missing_ok=True)
   assert await P.counts()==before;record('exact82-read-replay-first-receipt',kind=k)
   for fault in ['cargo','audit']:
    p=await payload(c,k);before=await P.counts();n=await P.numbers();table,condition=('timbangan_muatan','true')if fault=='cargo'else('timbangan_audit',"NEW.aksi='SIMPAN_TIMBANG_1'")
    async with Session()as db:await db.execute(text(f"CREATE FUNCTION fixture_fail_first() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF {condition} THEN RAISE EXCEPTION 'synthetic first rollback'; END IF; RETURN NEW; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_fail BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_fail_first()'));await db.commit()
    try:z=await post(c,k,p);assert z.status_code==503 and await P.counts()==before and await P.numbers()==n,(fault,z.text)
    finally:
     async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_fail_first()'));await db.commit()
    assert(await post(c,k,p)).status_code==200;record('first-atomic-whole-unit-rollback',kind=k,point=fault)
   p=await payload(c,k);protected=await P.outside();z=await post(c,k,p);assert z.status_code==200 and await P.outside()==protected;record('first-no-master-stock-order-shared-receipt-effects',kind=k,outside_tables=len(protected))
   # Newly created Native and Rust tickets traverse the same existing second-weigh writer.
   p,q=await payload(c,k),await payload(c,k);os.environ[FLAG]='0';x=await post(c,k,p);os.environ[FLAG]='1';y=await post(c,k,q);a,b=P.ident(x.json()),P.ident(y.json());second_stamp=STAMP
   for id in [a,b]:
    second=await B.payload(c,id,waktu=second_stamp);z=await B.post(c,id,second);assert z.status_code==200,z.text
   assert await state(a)==await state(b);d=await V.raw(b);assert d['ticket']['status_tiket']=='SELESAI';before=await P.counts();z=await post(c,k,q);assert z.json()==y.json()and await V.raw(b)==d and await P.counts()==before;record('first-second-finish-initial-replay-invariant',kind=k)
  # All internal kinds share the same MSK number allocator, without merging intents.
  ps=[await payload(c,k)for k in KINDS];zs=await asyncio.gather(*(post(c,k,p)for k,p in zip(KINDS,ps)));assert all(z.status_code==200 for z in zs);ids=[P.ident(z.json())for z in zs]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(ids))==len(set(codes))==5;record('first-five-kinds-one-number-series',unique_numbers=5)
async def seed():
 await A.seed();await E.seed_external()
 from app.timbangan.models import TimbanganKendaraan
 async with Session()as db:db.add(TimbanganKendaraan(id=920,nomor_polisi='W 123 UJ',status='aktif',catatan='Armada sintetis tersimpan'));await db.commit()
async def prepare(page,origin,k,mode):
 from playwright.async_api import expect
 await page.goto(origin+'/timbangan/pilih/MASUK');await page.locator('a[href="'+path(k)+'"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0)
 for d in await page.locator('form[data-simpan-luring] details').all():
  if not await d.get_attribute('open'):await d.locator('summary').first.click()
 if mode=='react':await page.locator('#inbound-supplier').fill('Pemasok sintetis');await page.get_by_role('option',name='Pemasok sintetis',exact=False).click()
 else:await page.locator('select[name="supplier_id"]').select_option('1')
 for name,value in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'),('nama_sopir','Sopir sintetis'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('berat_acuan_kg','9900'),('nomor_acuan','NOTA-SINTETIS'),('catatan','Catatan sintetis'),('waktu',STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
 return await page.locator('[name="kunci"]').input_value()
async def check_open(page,origin,id):
 from playwright.async_api import expect
 await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible()
 async with Session()as db:code=(await db.get(T,id)).kode
 await page.goto(origin+'/timbangan/tiket?tab=truk');await page.locator('[name="q"]').first.fill(code);await page.get_by_role('button',name='Cari',exact=True).click();await expect(page.locator(f'a[href="/timbangan/tiket/{id}"]')).to_have_count(1)
async def second_ui(page,origin,id):
 from playwright.async_api import expect
 await page.locator(f'a[href="/timbangan/tiket/{id}"]').click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible()
 for d in await page.locator('form[data-simpan-luring] details').all():
  if not await d.get_attribute('open'):await d.locator('summary').first.click()
 for name,value in [('berat_kg','5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('berat_acuan_kg','9900'),('nomor_acuan','NOTA-SINTETIS')]:await page.locator('[name="'+name+'"]').fill(value)
 key=await page.locator('[name="kunci"]').input_value()
 async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="selesai"]').click()
 z=await pending.value;data=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'and P.ident(data)==id;await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
 d=await V.raw(id);assert d['ticket']['status_tiket']=='SELESAI'and float(d['ticket']['timbang1_kg'])==15000 and len(d['audits'])==2;record('operator-first-through-second-finish-history',width=390,same_ticket=True,original_first_weight_preserved=True)
async def browser_flow():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0;skip=int(os.getenv('UI_SKIP','0'))
    for k in KINDS:
     for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
      index+=1
      if index<=skip:continue
      os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'if mode=='react'else'0';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
      try:
       key=await prepare(page,origin,k,mode);before=await P.counts();await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-first-form.png'),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;data=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-first-incoming-writer')=='laravel-rust';id=P.ident(data);await delta(before,await P.counts());d=await state(id);assert d['status_tiket']=='TERBUKA'and len(d['audits'])==1;await check_open(page,origin,id);await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-first-active.png'),full_page=True);assert not errors,errors;record('operator-first-detail-active',kind=k,mode=mode,width=width,one_open_ticket_one_audit=True)
       if k==KINDS[0]and mode=='react'and width==390:await second_ui(page,origin,id);await page.screenshot(path=str(OUT/'operator-first-second-finished.png'),full_page=True)
      except Exception:
       await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{k}-{mode}-{width}-failure.html').write_text(await page.content());raise
      finally:await ctx.close()
   finally:await browser.close()
async def ack_browser():
 from playwright.async_api import async_playwright,expect
 k=KINDS[2];os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());original=rr._KLIEN.post
   try:
    key=await prepare(page,origin,k,'react');doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts()
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic first committed ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    z=await pending.value;assert z.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await delta(before,await P.counts());after=await P.counts();n=await P.numbers();assert await page.evaluate('window.__fixtureDocument')==doc
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    z=await pending.value;data=await E.saved_answer(key);assert z.status==200 and await P.counts()==after and await P.numbers()==n;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.screenshot(path=str(OUT/'first-ACK-recovered.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await check_open(page,origin,P.ident(data));record('first-mobile-ACK-recovery-ui',width=390,same_ticket_number=True)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()
async def old_queue_cutover():
 from playwright.async_api import async_playwright
 import uvicorn
 async def build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 for k,mode,width in [(KINDS[0],'native',390),(KINDS[2],'react',390),(KINDS[3],'native',1280),(KINDS[4],'react',1280)]:
  os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'old82-{k}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/first_incoming_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release82-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='1b62b91b35170ff78f5dd90462512f89a0de8aff';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old82 did not start')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     key=await prepare(page,origin,k,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type="submit"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert(await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;data=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-first-incoming-writer')=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc;await delta(before,await P.counts());await page.screenshot(path=str(OUT/f'cutover-{k}-{mode}-{width}.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await check_open(page,origin,P.ident(data));record('exact82-first-offline-same-tab-cutover',kind=k,mode=mode,width=width,same_document_origin_key=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()

async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);k=KINDS[0]
  if not (C==41 and os.getenv('GATE_RESUME')):
   for gate in ['capability','flag']:
    p=await payload(c,k);caps=dict(rr._KEMAMPUAN);original=rr._KLIEN.post;calls=[]
    async def spy(*args,**kw):
     if args[0]==ENDPOINT:calls.append(args[0])
     return await original(*args,**kw)
    rr._KLIEN.post=spy
    if gate=='capability':rr._KEMAMPUAN.pop('first_regular_incoming_v1')
    else:os.environ[FLAG]='0'
    try:z=await post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-first-incoming-writer')is None and not calls,z.text
    finally:rr._KLIEN.post=original;rr._KEMAMPUAN=caps;os.environ[FLAG]='1'
    record('first-native-before-dispatch',gate=gate)
   p=await payload(c,k);before=await P.counts();n=await P.numbers();await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
   try:z=await post(c,k,p);assert z.status_code==409 and await P.counts()==before and await P.numbers()==n,z.text
   finally:await rr.tutup();await rr.mulai()
   z=await post(c,k,p);assert z.status_code==200;before=await P.counts();os.environ[FLAG]='0'
   try:retry=await post(c,k,p);assert retry.status_code==200 and retry.json()==z.json()and await P.counts()==before
   finally:os.environ[FLAG]='1'
   record('first-backend-flag-off-rollback-and-native-receipt-replay',same_key=True)
   cases=[('supplier',"UPDATE suppliers SET status='nonaktif' WHERE id=1","UPDATE suppliers SET status='aktif' WHERE id=1",409),('kind',"UPDATE timbangan_jenis SET nama=nama||' berubah' WHERE kode='GABAH_BASAH'",None,409),('vehicle',"UPDATE timbangan_kendaraan SET catatan='berubah' WHERE id=920","UPDATE timbangan_kendaraan SET catatan='Armada sintetis tersimpan' WHERE id=920",409),('driver',"UPDATE timbangan_sopir SET nama='Sopir berubah' WHERE id=910","UPDATE timbangan_sopir SET nama='Sopir sintetis' WHERE id=910",409),('alias',"INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) SELECT kunci_nama,nama,id FROM timbangan_sopir WHERE id=910","DELETE FROM timbangan_sopir_alias",409),('config',"INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_jembatan_kg','9000')","DELETE FROM timbangan_config WHERE kunci='kapasitas_jembatan_kg'",409),('access',f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'",403)]
   async with Session()as db:old_kind=await db.scalar(text("SELECT nama FROM timbangan_jenis WHERE kode='GABAH_BASAH'"))
   for label,sql,restore,expected in cases:
    p=await payload(c,k);before=await P.counts();n=await P.numbers();original=rr._KLIEN.post
    async def stale(*args,**kw):
     if args[0]==ENDPOINT:
      async with Session()as db:await db.execute(text(sql));await db.commit()
     return await original(*args,**kw)
    rr._KLIEN.post=stale
    try:z=await post(c,k,p);assert z.status_code==expected and await P.counts()==before and await P.numbers()==n,(label,z.status_code,z.text)
    finally:
     rr._KLIEN.post=original
     async with Session()as db:
      if restore:await db.execute(text(restore))
      else:await db.execute(text("UPDATE timbangan_jenis SET nama=:n WHERE kode='GABAH_BASAH'"),{'n':old_kind})
      await db.commit()
    assert(await post(c,k,p)).status_code==200;record('first-stale-preflight-atomic-rejection',kind=label,http=expected,same_key_retry=True)
  # Changed catalog must also invalidate Broken's projected cargo name.
  async with Session()as db:catalog=await db.scalar(text("SELECT nilai FROM setelan_pabrik WHERE kunci='jenis_hasil_samping:menir'"))
  p=await payload(c,'BROKEN_MASUK');before=await P.counts();n=await P.numbers();original=rr._KLIEN.post
  async def stale_catalog(*args,**kw):
   if args[0]==ENDPOINT:
    async with Session()as db:await db.execute(text("UPDATE setelan_pabrik SET nilai=:v WHERE kunci='jenis_hasil_samping:menir'"),{'v':json.dumps({**json.loads(catalog),'nama':'Nama berubah'})});await db.commit()
   return await original(*args,**kw)
  rr._KLIEN.post=stale_catalog
  try:z=await post(c,'BROKEN_MASUK',p);assert z.status_code==409 and await P.counts()==before and await P.numbers()==n,z.text
  finally:
   rr._KLIEN.post=original
   async with Session()as db:await db.execute(text("UPDATE setelan_pabrik SET nilai=:v WHERE kunci='jenis_hasil_samping:menir'"),{'v':catalog});await db.commit()
  record('first-broken-catalog-stale-no-write',http=409)
  for mode in ['foreign','day']:
   p=await payload(c,k);before=await P.counts();n=await P.numbers();original=rr._KLIEN.post
   async def alter(*args,**kw):
    if args[0]==ENDPOINT:
     if mode=='day':
      plan=json.loads(kw['json']['payload']);plan['series']['date']=(B.sekarang()-timedelta(days=1)).date().isoformat();kw['json']={'payload':json.dumps(plan,separators=(',',':'),allow_nan=False)};refresh_proof(kw)
     else:
      headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claims=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claims['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claims,separators=(',',':')).encode()).decode().rstrip('=');headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
    return await original(*args,**kw)
   rr._KLIEN.post=alter
   try:z=await post(c,k,p);assert z.status_code==(403 if mode=='foreign'else 409)and await P.counts()==before and await P.numbers()==n,z.text
   finally:rr._KLIEN.post=original
   record('first-foreign-company-or-numbering-day',kind=mode,http=z.status_code)
  p=await payload(c,k);before=await P.counts();z=await post(c,k,p,**{'x-timbangan-akun':'102'});assert z.status_code==403 and await P.counts()==before;record('first-queue-actor-mismatch',http=403)
  # Boundaries must not enter the new writer; Native may register a genuinely new master.
  for mode,opts in [('new-vehicle',{'nomor_polisi':'W 456 UJ'}),('new-driver',{'nama_sopir':'Sopir baru sintetis'}),('no-queue',{})]:
   p=await payload(c,k,**opts);original=rr._KLIEN.post;calls=[]
   async def spy(*args,**kw):
    if args[0]==ENDPOINT:calls.append(args[0])
    return await original(*args,**kw)
   rr._KLIEN.post=spy
   try:z=await c.post(path(k),data=p)if mode=='no-queue'else await post(c,k,p);assert z.status_code==(303 if mode=='no-queue'else 200)and not calls and z.headers.get('x-teraflow-first-incoming-writer')is None,(mode,z.status_code,z.text)
   finally:rr._KLIEN.post=original
   record('first-excluded-path-stays-native',kind=mode)
  # A concurrent old Native request can win after preflight. Never fall back after that Rust POST.
  for mode in ['queued','plain']:
   p=await payload(c,k);before=await P.counts();original=rr._KLIEN.post;ran=False
   async def native_wins(*args,**kw):
    nonlocal ran
    if args[0]==ENDPOINT and not ran:
     ran=True;os.environ[FLAG]='0'
     try:w=await post(c,k,p)if mode=='queued'else await c.post(path(k),data=p);assert w.status_code==(200 if mode=='queued'else 303),w.text
     finally:os.environ[FLAG]='1'
     refresh_proof(kw)
    return await original(*args,**kw)
   rr._KLIEN.post=native_wins
   try:z=await post(c,k,p);assert z.status_code==(200 if mode=='queued'else 409),z.text
   finally:rr._KLIEN.post=original
   after=await P.counts();assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_muatan','timbangan_audit','proses_terpadu'])and after['timbangan_penimbangan']==before['timbangan_penimbangan'];n=await P.numbers();retry=await post(c,k,p);assert retry.status_code==200 and await P.numbers()==n;final=await P.counts();assert all(final[t]==after[t]for t in after if t!='timbangan_kiriman')and final['timbangan_kiriman']==before['timbangan_kiriman']+1;record('first-native-winner-after-preflight',mode=mode,rust_http=z.status_code,one_ticket_one_audit=True)
  # Both independent queued writers share Native's MSK counter row.
  p,q=await payload(c,k),await P.payload(c);zs=await asyncio.gather(post(c,k,p),P.post(c,q));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];ids=[P.ident(z.json())for z in zs]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(codes))==2;record('first-and-partai-concurrent-number-series',unique_numbers=2)

async def boundaries():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);k=KINDS[0]
  async with Session()as db:await db.execute(text('INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) SELECT kunci_nama,nama,id FROM timbangan_sopir WHERE id=910'));await db.commit()
  original=rr._KLIEN.post;calls=[]
  async def spy(*args,**kw):
   if args[0]==ENDPOINT:calls.append(args[0])
   return await original(*args,**kw)
  rr._KLIEN.post=spy
  try:p=await payload(c,k);z=await post(c,k,p);assert z.status_code==200 and not calls and z.headers.get('x-teraflow-first-incoming-writer')is None,z.text
  finally:
   rr._KLIEN.post=original
   async with Session()as db:await db.execute(text('DELETE FROM timbangan_sopir_alias'));await db.commit()
  record('first-existing-driver-alias-native-before-post',one_ticket=True)
  p=await payload(c,'MENIR_MASUK');rr._KLIEN.post=spy
  try:z=await post(c,'MENIR_MASUK',p);assert z.status_code==200 and not calls and z.headers.get('x-teraflow-first-incoming-writer')is None,z.text
  finally:rr._KLIEN.post=original
  record('first-external-kind-native-before-post')
  p=await payload(c,k);z=await post(c,k,p);assert z.status_code==200;before=await P.counts();n=await P.numbers()
  async with Session()as db:await db.execute(text("UPDATE suppliers SET status='nonaktif' WHERE id=1"));await db.commit()
  try:retry=await post(c,k,p);assert retry.status_code==200 and retry.json()==z.json()and await P.counts()==before and await P.numbers()==n
  finally:
   async with Session()as db:await db.execute(text("UPDATE suppliers SET status='aktif' WHERE id=1"));await db.commit()
  record('first-existing-receipt-before-changed-master-validation')

async def main():
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_regular_incoming_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='browser':await browser_flow()
  elif phase=='recovery':await ack_browser();await old_queue_cutover()
  elif phase=='gates':await gates()
  elif phase=='boundaries':await boundaries()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
