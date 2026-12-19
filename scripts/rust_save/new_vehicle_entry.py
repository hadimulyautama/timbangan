"""Synthetic first-weigh master creation; same Native routes and canonical schema."""
import os,sys,asyncio,json,re,uuid,hashlib,socket,copy
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
import httpx
from sqlalchemy import text,select
import first_incoming_entry as X
import first_jasa_entry as J
import bebas_two_first_entry as Z
B,A,P,V,E=X.B,X.A,X.P,X.V,X.E
ROOT,OUT,C,Session,rr,T=X.ROOT,X.OUT,X.C,X.Session,X.rr,X.T
FLAG='TERAFLOW_RUST_FIRST_NEW_VEHICLE';results=[];counter=0
FAMILIES={'incoming':(X,'x-teraflow-first-incoming-writer'),'jasa':(J,'x-teraflow-first-jasa-writer'),'bebas':(Z,'x-teraflow-bebas-two-first-writer')}
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,outcome='IN_PROGRESS',production=False),indent=2))
def plate():
 global counter
 counter+=1;return f'NV {1000+counter} UI'
async def payload(c,f,k,**opts):return await FAMILIES[f][0].payload(c,k,nomor_polisi=opts.pop('nomor_polisi',plate()),**opts)
async def post(c,f,k,p,**headers):return await FAMILIES[f][0].post(c,k,p,**headers)
async def counts():
 d=await P.counts()
 async with Session()as db:d['vehicles']=await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'))
 return d
async def normalized(id,expected_plate):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None);raw=await V.raw(id);t=raw['ticket'];vid=t['kendaraan_id'];assert t['nomor_polisi']==expected_plate and vid is not None
 async with Session()as db:master=json.loads(await db.scalar(text('SELECT to_jsonb(v)::text FROM timbangan_kendaraan v WHERE id=:id'),{'id':vid}))
 assert master['nomor_polisi']==expected_plate and master['status']=='aktif'and master['catatan']is None and master['created_at']and master['updated_at']
 md=d['process']['metadata_domain'];assert md['kendaraan_id']==vid and md['nomor_polisi']==expected_plate
 d['kendaraan_id']='canonical-master';d['nomor_polisi']='canonical-plate';md['kendaraan_id']='canonical-master';md['nomor_polisi']='canonical-plate'
 d['audits']=[dict(aksi=a['aksi'],ringkasan=a['ringkasan'].replace(expected_plate,'canonical-plate'),sesudah=json.loads(a['nilai_sesudah']))for a in raw['audits']];return d
async def outside():
 d=await P.outside();d.pop('timbangan_kendaraan');d.pop('timbangan_pemeriksaan');return d
async def rollback(id,f,k,p,answer):
 q=ROOT/'tools'/f'new-vehicle-replay-{C}.json';q.write_text(json.dumps(dict(id=id,path=FAMILIES[f][0].path(k),payload=p,answer=answer)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/new_vehicle_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(q),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release89-reader')});assert await child.wait()==0
 finally:q.unlink(missing_ok=True)
async def second(c,id,temporary,native=False,**opts):
 p=await B.payload(c,id,aksi='sementara'if temporary else'selesai',berat_kg='5100'if temporary else'5000',waktu=X.STAMP,**opts)
 async with Session()as db:t=await db.get(T,id);jasa=t.jasa;bebas=t.arah=='BEBAS'
 if bebas:p.pop('berat_acuan_kg',None);p.pop('nomor_acuan',None)
 flag=('TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA'if temporary else'TERAFLOW_RUST_SIMPAN_KEDUA_JASA')if jasa else('TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS'if temporary else'TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS')if bebas else('TERAFLOW_RUST_SIMPAN_SEMENTARA'if temporary else'TERAFLOW_RUST_SIMPAN_KEDUA')
 os.environ[flag]='0'if native else'1'
 try:z=await B.post(c,id,p)
 finally:os.environ[flag]='1'
 assert z.status_code==200,z.text;return p,z.json()
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await outside()
  matrix=[('incoming',k)for k in X.KINDS]+[('jasa',k)for k in J.KINDS]+[('bebas','BEBAS')]
  for f,k in matrix:
   n,p=await payload(c,f,k),await payload(c,f,k);before=await counts();os.environ[FLAG]='0';a=await post(c,f,k,n);os.environ[FLAG]='1';z=await post(c,f,k,p);assert a.status_code==z.status_code==200 and z.headers.get(FAMILIES[f][1])=='laravel-rust',(f,k,a.text,z.text)
   left,right=P.ident(a.json()),P.ident(z.json());assert await normalized(left,n['nomor_polisi'])==await normalized(right,p['nomor_polisi']),(f,k);assert(await counts())['vehicles']==before['vehicles']+2;record('new-vehicle-first-native-rust-parity',family=f,kind=k,one_master_per_plate=True,one_ticket_audit_receipt=True)
   initial=(await V.raw(right))['ticket']
   for temporary in [True,False]:
    await second(c,left,temporary,True);await second(c,right,temporary);assert await normalized(left,n['nomor_polisi'])==await normalized(right,p['nomor_polisi']),(f,k,temporary)
   final=await V.raw(right);t=final['ticket'];assert t['status_tiket']=='SELESAI'and len(final['audits'])==3 and t['kendaraan_id']==initial['kendaraan_id']and t['timbang1_kg']==initial['timbang1_kg']and float(t['netto_timbangan_kg'])==10000
   before=await counts();z2=await post(c,f,k,p);assert z2.json()==z.json()and await counts()==before
   changed={**p,'nomor_polisi':plate()};assert(await post(c,f,k,changed)).status_code==409 and await counts()==before
   if k==('GABAH_BASAH'if f!='bebas'else'BEBAS'):await rollback(right,f,k,p,z.json());assert await counts()==before
   record('new-vehicle-same-ticket-full-loop-replay-rollback',family=f,kind=k,master_id_preserved=True,raw_first_preserved=True,transaction_audits=3)
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   p=await payload(c,f,k);before=await counts();zs=await asyncio.gather(*(post(c,f,k,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];after=await counts();assert all(after[t]==before[t]+1 for t in ['vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman']);record('new-vehicle-same-intent-parallel-four',family=f,one_master_ticket_audit=True)
   shared=plate();p,q=await payload(c,f,k,nomor_polisi=shared),await payload(c,f,k,nomor_polisi=shared);before=await counts();zs=await asyncio.gather(post(c,f,k,p),post(c,f,k,q));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];ids=[P.ident(z.json())for z in zs];assert ids[0]!=ids[1];raw=[(await V.raw(i))['ticket']for i in ids];assert raw[0]['kendaraan_id']==raw[1]['kendaraan_id'];after=await counts();assert after['vehicles']==before['vehicles']+1 and after['timbangan_transaksi']==before['timbangan_transaksi']+2
   for body,z in zip([p,q],zs):assert(await post(c,f,k,body)).json()==z.json()
   assert await counts()==after;record('two-intents-same-new-plate-one-master-two-tickets',family=f,one_master=True,two_tickets=True)
   p=await payload(c,f,k);old=rr._KLIEN.post;native=B.service._simpan_timbang_pertama_native
   async def forbidden(*a,**kw):raise AssertionError('Native fallback after dispatch is forbidden')
   async def lost(*a,**kw):
    z=await old(*a,**kw)
    if a[0]==FAMILIES[f][0].ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK loss')
    return z
   rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbidden
   try:z=await post(c,f,k,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=old
   before=await counts()
   try:assert(await post(c,f,k,p)).status_code==200 and await counts()==before
   finally:B.service._simpan_timbang_pertama_native=native
   record('new-master-ACK-loss-no-native-fallback-replay',family=f,same_key=True)
  assert await outside()==protected;record('all-unrelated-tables-stock-orders-receipts-unchanged',tables=len(protected))
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   for label in ['flag','missing-capability','old89']:
    p=await payload(c,f,k);caps=dict(rr._KEMAMPUAN);original=rr._KLIEN.post;calls=[];binary=os.environ['TERAFLOW_RUST_BIN']
    if label=='flag':os.environ[FLAG]='0'
    elif label=='missing-capability':rr._KEMAMPUAN.pop('first_new_vehicle_v1',None)
    else:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release89-reader');await rr.mulai();original=rr._KLIEN.post
    async def spy(*a,**kw):calls.append(a[0]);return await original(*a,**kw)
    rr._KLIEN.post=spy
    try:z=await post(c,f,k,p);assert z.status_code==200 and not calls and z.headers.get(FAMILIES[f][1])is None,z.text
    finally:
     rr._KLIEN.post=original;os.environ[FLAG]='1';rr._KEMAMPUAN=caps
     if label=='old89':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
    record('new-vehicle-before-dispatch-native-selection',family=f,condition=label)
   for body in [{'nomor_polisi':'not a plate'},{'jumlah_karung':'1,5'},{'berat_kg':'0'},{'berat_kg':'nan'}]:
    p=await payload(c,f,k,**body);before=await counts();numbers=await P.numbers();z=await post(c,f,k,p);assert z.status_code==422 and await counts()==before and await P.numbers()==numbers,(f,body,z.status_code,z.text);record('invalid-before-master-number-ticket',family=f,input=body)
   for h,status in [({'x-timbangan-akun':'102'},403),({'x-timbangan-kiriman':str(uuid.uuid4())},409)]:
    p=await payload(c,f,k);before=await counts();z=await post(c,f,k,p,**h);assert z.status_code==status and await counts()==before,z.text;record('new-vehicle-actor-key-scope-gate',family=f,http=status)
  f,k='incoming','GABAH_KERING'
  for table in ['timbangan_muatan','timbangan_audit']:
   p=await payload(c,f,k);before=await counts();numbers=await P.numbers()
   async with Session()as db:
    await db.execute(text("CREATE FUNCTION fixture_new_vehicle_fail() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'synthetic rollback'; END$$"));await db.execute(text(f'CREATE TRIGGER fixture_new_vehicle_fail BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_new_vehicle_fail()'));await db.commit()
   try:z=await post(c,f,k,p);assert z.status_code==503 and await counts()==before and await P.numbers()==numbers,z.text
   finally:
    async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_new_vehicle_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_new_vehicle_fail()'));await db.commit()
   z=await post(c,f,k,p);assert z.status_code==200 and(await counts())['vehicles']==before['vehicles']+1;record('new-master-counter-ticket-audit-receipt-atomic-rollback',fault=table)
  # A concurrent registrar owns its existing metadata; insert must never reactivate/overwrite it.
  p=await payload(c,f,k);old=rr._KLIEN.post;inserted=[]
  async def concurrent(*a,**kw):
   if a[0]==X.ENDPOINT and not inserted:
    from app.timbangan.models import TimbanganKendaraan
    async with Session()as db:
     master=TimbanganKendaraan(nomor_polisi=p['nomor_polisi'],status='nonaktif',catatan='Existing metadata must survive');db.add(master);await db.commit();inserted.append(master.id)
   return await old(*a,**kw)
  rr._KLIEN.post=concurrent
  try:z=await post(c,f,k,p);assert z.status_code==200,z.text
  finally:rr._KLIEN.post=old
  async with Session()as db:
   master=json.loads(await db.scalar(text('SELECT to_jsonb(v)::text FROM timbangan_kendaraan v WHERE id=:id'),{'id':inserted[0]}));assert master['status']=='nonaktif'and master['catatan']=='Existing metadata must survive'
  assert(await V.raw(P.ident(z.json())))['ticket']['kendaraan_id']==inserted[0];record('concurrent-master-existing-status-not-overwritten')

def ui_flags(mode):
 for flag in ['TERAFLOW_REACT_BARANG_MASUK_UI','TERAFLOW_REACT_JASA_MASUK','TERAFLOW_REACT_JASA_TIMBANG','TERAFLOW_REACT_TIMBANG_KEDUA']:
  os.environ[flag]='1'if mode=='react'else'0'
 os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_JASA']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1'
async def prepare_ui(page,origin,f,k,mode,customer=1):
 module=FAMILIES[f][0]
 key=await module.prepare(page,origin,k,mode,*([]if f=='incoming'else[customer]));value=plate();await page.locator('[name="nomor_polisi"]').fill(value);return key,value
async def finish_ui(page,origin,id,f,mode,expected_plate):
 from playwright.async_api import expect
 await X.check_open(page,origin,id);await page.locator(f'a[href="/timbangan/tiket/{id}"]').click();initial=(await V.raw(id))['ticket']
 for temporary in [True,False]:
  await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0)
  for d in await page.locator('form[data-simpan-luring] details').all():
   if not await d.get_attribute('open'):await d.locator('summary').first.click()
  fields=[('berat_kg','5100'if temporary else'5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('waktu',X.STAMP)]
  if f!='bebas':fields += [('berat_acuan_kg','9950'),('nomor_acuan','NOTA-SINTETIS')]
  for name,value in fields:await page.locator('[name="'+name+'"]').fill(value)
  key=await page.locator('[name="kunci"]').input_value()
  async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="'+('sementara'if temporary else'selesai')+'"]').click()
  z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'and P.ident(answer)==id;await page.wait_for_url('**/timbangan/'+('tiket/'if temporary else'transaksi/')+str(id)+'?ok=*')
  raw=await V.raw(id);assert raw['ticket']['status_tiket']==('TERBUKA'if temporary else'SELESAI')and len(raw['audits'])==(2 if temporary else 3)
 raw=await V.raw(id);assert all(raw['ticket'][k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','pelanggan_id','jasa','jasa_id','supplier_id','aturan_snapshot','kendaraan_id','nomor_polisi']);await normalized(id,expected_plate)
 await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
async def browser():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
     for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
      index+=1
      if index<=int(os.getenv('UI_SKIP','0')):continue
      ui_flags(mode);ctx=await J.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=f+'-'+mode+'-'+str(width)
      try:
       key,value=await prepare_ui(page,origin,f,k,mode);await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True);before=await counts()
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+FAMILIES[f][0].path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get(FAMILIES[f][1])=='laravel-rust';id=P.ident(answer);assert(await counts())['vehicles']==before['vehicles']+1;await finish_ui(page,origin,id,f,mode,value);await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True);assert not errors,errors;record('new-vehicle-operator-first-active-draft-finish-detail-history',family=f,mode=mode,width=width,one_master=True,one_ticket=True,audits=3)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:await ctx.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 for f,k,mode,width in [(f,k,m,w)for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]for m,w in [('native',390),('react',1280)]]:
  ui_flags(mode);sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;label=f+'-'+mode;log=(OUT/(label+'-old89.log')).open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/new_vehicle_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release89-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='d6a9a8dda18cf480d3441bb2150b33931ec6af0d';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact89 server did not start')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await J.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     key,value=await prepare_ui(page,origin,f,k,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type="submit"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+FAMILIES[f][0].path(k))as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get(FAMILIES[f][1])=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc;after=await counts();assert all(after[t]==before[t]+1 for t in ['vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman']);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),f,mode,value);await page.screenshot(path=str(OUT/(label+'-cutover89.png')),full_page=True);record('new-vehicle-exact89-old-queue-same-tab-cutover',family=f,mode=mode,width=width,same_document_origin_key=True,one_master_ticket=True)
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()


 # UI ACK recovery uses the unchanged queue code; API ACK matrix covers all three families.
 ui_flags('react')
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await J.context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());old=rr._KLIEN.post;f,k='incoming','GABAH_KERING'
   try:
    key,value=await prepare_ui(page,origin,f,k,'react');before=await counts()
    async def lost(*a,**kw):
     z=await old(*a,**kw)
     if a[0]==X.ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic new-vehicle ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+X.path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    assert(await pending.value).status==503;rr._KLIEN.post=old;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();after=await counts();assert all(after[t]==before[t]+1 for t in ['vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+X.path(k))as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    assert(await pending.value).status==200 and await counts()==after;answer=await E.saved_answer(key);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),f,'react',value);await page.screenshot(path=str(OUT/'incoming-mobile-ACK-recovered.png'),full_page=True);record('new-vehicle-mobile-first-ACK-loss-retry-full-loop',width=390,one_master_ticket=True)
   finally:rr._KLIEN.post=old;await ctx.close();await b.close()

async def edges():
 import base64,hmac
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   if C==41 and os.getenv('EDGE_TRANSFER_ONLY'):continue
   if C==41 and os.getenv('EDGE_RESUME')and f=='incoming':continue
   if not(C==41 and os.getenv('EDGE_RESUME')and f=='jasa'):
    # Runtime flag must reject a fresh plan, but never hide a committed receipt.
    p=await payload(c,f,k);before=await counts();numbers=await P.numbers();await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
    try:z=await post(c,f,k,p);assert z.status_code==409 and await counts()==before and await P.numbers()==numbers,z.text
    finally:await rr.tutup();await rr.mulai()
    z=await post(c,f,k,p);assert z.status_code==200;before=await counts();os.environ[FLAG]='0'
    try:retry=await post(c,f,k,p);assert retry.status_code==200 and retry.json()==z.json()and await counts()==before
    finally:os.environ[FLAG]='1'
    record('new-vehicle-backend-flag-off-reject-before-master-replay-after-commit',family=f)
    # Excluded master/transport variants still use their established Native route.
    for label,opts in [('new-driver',{'nama_sopir':'Sopir baru '+f}),('no-queue',{})]:
     p=await payload(c,f,k,**opts);old=rr._KLIEN.post;calls=[]
     async def spy(*a,**kw):
      if a[0]==FAMILIES[f][0].ENDPOINT:calls.append(a[0])
      return await old(*a,**kw)
     rr._KLIEN.post=spy
     try:z=await c.post(FAMILIES[f][0].path(k),data=p)if label=='no-queue'else await post(c,f,k,p);assert z.status_code==(303 if label=='no-queue'else 200)and not calls,z.text
     finally:rr._KLIEN.post=old
     record('new-vehicle-excluded-path-remains-native',family=f,path=label)
    for change in ['foreign-company','access','driver-stale']:
     p=await payload(c,f,k);before=await counts();numbers=await P.numbers();old=rr._KLIEN.post
     async def stale(*a,**kw):
      if a[0]==FAMILIES[f][0].ENDPOINT:
       if change=='foreign-company':
        headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claims=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claims['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claims,separators=(',',':')).encode()).decode().rstrip('=');headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
       else:
        async with Session()as db:await db.execute(text(f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'"if change=='access'else"UPDATE timbangan_sopir SET nama='Sopir berubah' WHERE id=910"));await db.commit()
      return await old(*a,**kw)
     rr._KLIEN.post=stale
     try:z=await post(c,f,k,p);assert z.status_code==(409 if change=='driver-stale'else 403)and await counts()==before and await P.numbers()==numbers,(change,z.status_code,z.text)
     finally:
      rr._KLIEN.post=old
      async with Session()as db:await db.execute(text(f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'"));await db.execute(text("UPDATE timbangan_sopir SET nama='Sopir sintetis' WHERE id=910"));await db.commit()
     assert(await post(c,f,k,p)).status_code==200;record('new-vehicle-authority-stale-no-master-number-ticket',family=f,condition=change)
   # A queued Native writer may finish between plan and dispatch; receipt wins.
   p=await payload(c,f,k);before=await counts();old=rr._KLIEN.post;ran=False
   async def native_wins(*a,**kw):
    nonlocal ran
    if a[0]==FAMILIES[f][0].ENDPOINT and not ran:
     ran=True;os.environ[FLAG]='0'
     try:w=await post(c,f,k,p);assert w.status_code==200,w.text
     finally:os.environ[FLAG]='1'
     plan=json.loads(kw['json']['payload']);raw=kw['json']['payload']
     # Existing proof has only a short expiry; refresh it using the active family.
     import importlib
     proof=importlib.import_module({'incoming':'app.timbangan.barang_masuk.write.first','jasa':'app.timbangan.jasa_masuk.write.first','bebas':'app.timbangan.jasa_timbang.write.first_two'}[f]).proof
     kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(raw.encode()).hexdigest()})
    return await old(*a,**kw)
   rr._KLIEN.post=native_wins
   try:z=await post(c,f,k,p);assert z.status_code==200,z.text
   finally:rr._KLIEN.post=old
   after=await counts();assert all(after[t]==before[t]+1 for t in ['vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman']);record('new-vehicle-native-winner-receipt-one-master-ticket',family=f)
  # DAO is shared with existing first modes: old plan shape/state stays equivalent.
  from transfer_entry import payload as tp,post as ts
  for family in ['incoming','external','jasa','bebas','transfer']:
   if C==41 and os.getenv('EDGE_TRANSFER_ONLY')and family!='transfer':continue
   if family=='transfer':
    a,b=await tp(c),await tp(c);flag='TERAFLOW_RUST_TRANSFER_SIMPAN';send=lambda p:ts(c,p)
   elif family=='external':
    a,b=await X.payload(c,'MENIR_MASUK'),await X.payload(c,'MENIR_MASUK');flag='TERAFLOW_RUST_TIMBANG_PERTAMA_HASIL_SAMPING';send=lambda p:X.post(c,'MENIR_MASUK',p)
   else:
    kind='BEBAS'if family=='bebas'else'GABAH_KERING';mod=FAMILIES[family][0];a,b=await mod.payload(c,kind),await mod.payload(c,kind);flag={'incoming':'TERAFLOW_RUST_TIMBANG_PERTAMA_MASUK','jasa':'TERAFLOW_RUST_TIMBANG_PERTAMA_JASA','bebas':'TERAFLOW_RUST_BEBAS_DUA_PERTAMA'}[family];send=lambda p:mod.post(c,kind,p)
   os.environ[flag]='0';n=await send(a);os.environ[flag]='1';z=await send(b);assert n.status_code==z.status_code==200,(family,n.text,z.text);left,right=await A.state(P.ident(n.json())),await A.state(P.ident(z.json()));left['lintasan_transfer']=(await V.raw(P.ident(n.json())))['ticket']['lintasan_transfer'];right['lintasan_transfer']=(await V.raw(P.ident(z.json())))['ticket']['lintasan_transfer'];assert left==right,(family,left,right);record('shared-dao-known-master-native-rust-regression',family=family)


async def unicode_plate():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   bodies=[];ids=[]
   for native in [True,False]:
    canonical=plate();raw='  '+''.join(chr(ord(ch)+0xfee0)if ch!=' 'else'　'for ch in canonical.lower())+'  ';p=await payload(c,f,k,nomor_polisi=raw);os.environ[FLAG]='0'if native else'1'
    try:z=await post(c,f,k,p)
    finally:os.environ[FLAG]='1'
    assert z.status_code==200 and(z.headers.get(FAMILIES[f][1])=='laravel-rust')is(not native),z.text;id=P.ident(z.json());ids.append((id,canonical));bodies.append((p,z.json()))
   assert await normalized(*ids[0])==await normalized(*ids[1]);before=await counts()
   for p,answer in bodies:assert(await post(c,f,k,p)).json()==answer
   assert await counts()==before;record('unicode-NFKC-canonical-new-plate-native-rust-retry',family=f)
  p=await X.payload(c,'MENIR_MASUK',nomor_polisi=plate());old=rr._KLIEN.post;calls=[]
  async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
  rr._KLIEN.post=spy
  try:z=await X.post(c,'MENIR_MASUK',p);assert z.status_code==200 and not calls and z.headers.get('x-teraflow-first-incoming-writer')is None,z.text
  finally:rr._KLIEN.post=old
  record('external-new-vehicle-excluded-native-before-dispatch')

async def main():
 from app.timbangan import klien_produksi
 original_pf=klien_produksi._minta;pf_calls=[];pf_reads=[]
 async def forbidden_pf(*a,**kw):
  if a[0]=='GET':
   assert not klien_produksi.terkonfigurasi();pf_reads.append(a[1]);return await original_pf(*a,**kw)
  pf_calls.append(a[0]);raise AssertionError('Independent first-weigh must not mutate PadiFlow')
 klien_produksi._minta=forbidden_pf
 try:
  await X.seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_new_vehicle_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='edges':
   from hmu_core import Warehouse,PenempatanGudang
   async with Session()as db:
    db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang tujuan sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
   await edges()
  elif phase=='unicode':await unicode_plate()
  elif phase=='gates':await gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:await transactions()
  assert not pf_calls;record('no-padiflow-write',count=0,unconfigured_read_attempts=len(pf_reads))
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:klien_produksi._minta=original_pf;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
