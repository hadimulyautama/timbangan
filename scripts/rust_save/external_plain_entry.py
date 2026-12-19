"""Native receipt floor for plain incoming byproducts; owned synthetic fixtures only."""
import os,sys,asyncio,json,uuid,hashlib
from pathlib import Path
import httpx
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
import regular_plain_entry as R
import first_external_entry as E
F,B,A,P,N=R.F,R.B,R.A,R.P,R.N
ROOT,OUT,C=R.ROOT,R.OUT,R.C
KINDS=E.KINDS
FLAG='TERAFLOW_NATIVE_PLAIN_EXTERNAL_RECEIPT'
results=[]
SOURCE=hashlib.sha256(Path(N.__file__).read_bytes()).hexdigest()
BINARY=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,source_sha256=SOURCE,binary_sha256=BINARY,production=False),indent=2))
async def receipt(key):return await R.receipt(key)
async def send(c,p,id=None,k=KINDS[0]):
 z=await R.V.plain(c,p,id,kind=k);assert z.status_code==303 and 'ok='in z.headers.get('location',''),(z.status_code,z.text[:500],dict(z.headers));return z
async def new(c,k=KINDS[0],**opts):
 p=await F.payload(c,k,**opts);z=await send(c,p,k=k);return R.V.ident(z),p,z
async def body(c,id,shape='karung',aksi='sementara'):
 return await R.V.second_payload(c,id,aksi=aksi,jumlah_karung='0'if shape=='curah'else'200',tara_per_karung_kg='0'if shape=='curah'else'0,25')
async def old(path,p,**extra):
 file=ROOT/'tools'/f'external-old97-{C}.json';file.write_text(json.dumps(dict(path=path,payload=p,**extra)))
 try:
  proc=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_plain_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(file),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release97-reader')},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);out,_=await proc.communicate();assert proc.returncode==0,out.decode()
 finally:file.unlink(missing_ok=True)
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for k in KINDS:
   original=await E.catalog(k)
   for shape in ['karung','curah']:
    await E.set_catalog(k,json.dumps({**json.loads(original),'bentuk':shape}));outside=await E.outside()
    p,q=await E.payload(c,k,shape),await E.payload(c,k,shape)
    a=R.V.ident(await send(c,p,k=k));z=await F.post(c,k,q);assert z.status_code==200;id=P.ident(z.json())
    assert await B.snapshot(a)==await B.snapshot(id)
    saved=[(F.path(k),p,await receipt(p['kunci']))]
    # New catalogue edits must not overwrite the frozen original rule/measurements.
    await E.set_catalog(k,json.dumps({**json.loads(original),'bentuk':'curah'if shape=='karung'else'karung','nama':'Diubah sesudah timbang','aktif':False}))
    for action in ['sementara','selesai']:
     u,v=await body(c,a,shape,action),await body(c,id,shape,action)
     x=await send(c,u,a);y=await B.post(c,id,v);assert y.status_code==200,y.text
     if action=='sementara':assert x.headers.get('x-teraflow-native-plain-receipt')=='v1'and x.headers.get('x-teraflow-second-writer')is None
     assert await B.snapshot(a)==await B.snapshot(id)
     saved.append((f'/timbangan/tiket/{a}',u,await receipt(u['kunci'])))
    final=await B.snapshot(a);assert final['audits'].count('SIMPAN_TIMBANG_1')==final['audits'].count('SIMPAN_SEMENTARA')==final['audits'].count('SIMPAN_TIMBANG_2')==1 and final['status_tiket']=='SELESAI'
    before=await A.counts()
    for path,payload,answer in saved:
     z=await c.post(path,data=payload);assert z.status_code==303 and R.same_location(z.headers['location'],answer['tujuan'])and await A.counts()==before
     z=await c.post(path,data=payload,headers=A.headers(payload));assert z.status_code==200 and z.json()==answer and await A.counts()==before
     await old(path,payload,answer=answer,queued=True);assert await A.counts()==before
    await E.set_catalog(k,json.dumps({**json.loads(original),'bentuk':shape}))
    assert await E.outside()==outside
    record('five-external-kinds-plain-native-queued-rust-parity-frozen-rule',kind=k,shape=shape,receipts=3,stage_audits=[1,1,1],exact97_queue_replay=True,no_PF_effects=True)
    await E.set_catalog(k,json.dumps({**json.loads(original),'bentuk':shape}))
   await E.set_catalog(k,original)
  # One key has one first/draft; legitimate independent forms remain separate.
  p,q=await F.payload(c,KINDS[0]),await F.payload(c,KINDS[0]);before=await A.counts();zs=await asyncio.gather(*(send(c,p)for _ in range(4)));id=R.V.ident(zs[0]);assert len({R.V.ident(z)for z in zs})==1
  after=await A.counts();assert all(after[n]==before[n]+1 for n in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
  other=R.V.ident(await send(c,q));assert other!=id;before=await A.counts();assert R.V.ident(await send(c,p))==id and R.V.ident(await send(c,q))==other and await A.counts()==before
  assert(await R.V.plain(c,{**p,'berat_kg':'14000'},kind=KINDS[0])).status_code==409
  record('parallel-first-distinct-valid-forms-official-numbers',parallel=4,no_third_ticket=True)
  p=await body(c,id);zs=await asyncio.gather(*(send(c,p,id)for _ in range(4)));s=await B.snapshot(id);assert s['audits'].count('SIMPAN_SEMENTARA')==1
  assert(await R.V.plain(c,{**p,'berat_kg':'5100'},id)).status_code==409 and await B.snapshot(id)==s
  fresh=await body(c,id);await send(c,fresh,id);assert(await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==2
  record('parallel-draft-distinct-new-action-not-merged',parallel=4)
  # ACK losses preserve the original key and do not call another writer.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0])if id is None else await body(c,id);original=N._commit
   async def lost(db):await original(db);raise OperationalError('COMMIT',{},OSError('synthetic Native external ACK loss'))
   N._commit=lost
   try:z=await R.V.plain(c,p,id,kind=KINDS[0]);assert z.status_code==503 and p['kunci']in z.text
   finally:N._commit=original
   before=await A.counts();z=await send(c,p,id);assert await A.counts()==before
   record('external-native-committed-ACK-same-key-replay',stage=stage)
  # Native master registration and alias selection keep their current semantics.
  for label,opts in [('new',{'nomor_polisi':'W 789 ZZ','nama_sopir':'Sopir baru hasil samping '+str(C)}),('alias',{'nama_sopir':'Alias sintetis'})]:
   if label=='alias':
    async with B.Session()as db:await db.execute(text("INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id)VALUES('alias sintetis','Alias sintetis',910)"));await db.commit()
   id,p,z=await new(c,**opts)
   for action in ['sementara','selesai']:await send(c,await body(c,id,aksi=action),id)
   async with B.Session()as db:
    t=await db.get(B.TimbanganTransaksi,id);assert t.nama_sopir==('Sopir sintetis'if label=='alias'else opts['nama_sopir'])and t.status_tiket=='SELESAI'
   before=await A.counts();assert R.V.ident(await send(c,p))==id and await A.counts()==before
   record('external-new-identity-or-confirmed-alias-whole-loop',mode=label)
  # Atomically roll back receipt, ticket, number, audit and newly typed identities.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0],nomor_polisi='W 456 XX',nama_sopir='Sopir gagal sintetis '+str(C))if id is None else await body(c,id);before=await A.counts();numbers=await P.numbers()
   async with B.Session()as db:
    masters=await db.scalar(text('SELECT count(*) FROM timbangan_sopir'));vehicles=await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'))
    action='SIMPAN_TIMBANG_1'if id is None else'SIMPAN_SEMENTARA'
    await db.execute(text("CREATE FUNCTION fixture_external_fail()RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='"+action+"' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_external_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_external_fail()'));await db.commit()
   try:
    z=await R.V.plain(c,p,id,kind=KINDS[0]);assert z.status_code in(303,503)and 'ok='not in z.headers.get('location','')and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
    async with B.Session()as db:assert await db.scalar(text('SELECT count(*) FROM timbangan_sopir'))==masters and await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'))==vehicles
   finally:
    async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_external_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_external_fail()'));await db.commit()
   await send(c,p,id);record('external-native-atomic-unit-rollback',stage=stage)
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  id,p,_=await new(c);q=await body(c,id);await send(c,q,id);before=await A.counts();os.environ[FLAG]='0'
  try:
   assert R.V.ident(await send(c,p))==id and R.V.ident(await send(c,q,id))==id and await A.counts()==before
   fresh=await body(c,id);z=await R.V.plain(c,fresh,id);assert z.status_code==503 and await A.counts()==before
   x=await F.payload(c,'GABAH_KERING');z=await R.send(c,x,k='GABAH_KERING');assert z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
  finally:os.environ[FLAG]='1'
  record('external-flag-replay-hold-internal97-rust-unaffected')
  id,_,_=await new(c);a,b=await body(c,id),await body(c,id);await send(c,a,id);before=await A.counts();z=await R.V.plain(c,b,id);assert z.status_code==409 and await A.counts()==before
  record('external-stale-form-proof-held',http=409)
  id,_,_=await new(c);p=await body(c,id);p.pop('native_receipt_proof');await old(f'/timbangan/tiket/{id}',p,new_intent=True);before=await A.counts();z=await R.V.plain(c,p,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'not in z.text and await A.counts()==before and await receipt(p['kunci'])is None
  record('exact97-old-plain-unknown-ACK-held-without-fake-receipt',no_blind_retry=True)
  for key in ['', 'legacy-'+uuid.uuid4().hex[:15]]:
   p=await F.payload(c,KINDS[0]);p['kunci']=key;z=await send(c,p);assert z.headers.get('x-teraflow-native-plain-receipt')is None
  record('external-no-uuid-stays-legacy')
  # Product and company auth use the same existing gate, verified on this new scope.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0])if id is None else await body(c,id);before=await A.counts()
   token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={B.security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as foreign:
    foreign.cookies.set(B.security.NAMA_COOKIE,token);z=await R.V.plain(foreign,p,id,kind=KINDS[0])
   assert z.status_code in(303,403)and 'ok='not in z.headers.get('location','')and await A.counts()==before
   original=N._reserve
   async def revoked(*a,**kw):
    item=await original(*a,**kw)
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
    return item
   N._reserve=revoked
   try:z=await R.V.plain(c,p,id,kind=KINDS[0]);assert z.status_code in(303,403)and 'ok='not in z.headers.get('location','')and await A.counts()==before and await receipt(p['kunci'])is None
   finally:
    N._reserve=original
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   record('external-company-and-revoked-access-denied',stage=stage)
  # Full Native loop with the sidecar stopped is the new rollback floor.
  await B.rr.tutup()
  try:
   id,_,_=await new(c)
   for action in ['sementara','selesai']:
    z=await send(c,await body(c,id,aksi=action),id);assert z.headers.get('x-teraflow-native-plain-receipt')=='v1'and z.headers.get('x-teraflow-second-writer')is None
   s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_SEMENTARA')==1
  finally:await B.rr.mulai()
  record('external-whole-loop-native-floor-sidecar-down')
async def browser():
 # Reuse the proven no-JS entry point, now on byproduct scope and Native ACK.
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width,k,shape in [(390,KINDS[0],'karung'),(1280,KINDS[1],'curah')]:
     ctx=await browser.new_context(viewport={'width':width,'height':844},java_script_enabled=False);await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();original=N._commit
     try:
      await page.goto(origin+F.path(k)+'?mode=native');await page.wait_for_load_state('networkidle')
      for det in await page.locator('form[data-simpan-luring] details').all():
       if not await det.get_attribute('open'):await det.locator('summary').first.click()
      await page.locator('select[name=supplier_id]').select_option('1')
      for name,value in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'),('nama_sopir','Sopir sintetis')]:await page.locator('[name="'+name+'"]').fill(value)
      if shape=='karung':
       await page.locator('[name=jumlah_karung]').fill('200');await page.locator('[name=tara_per_karung_kg]').fill('0.25')
      key=await page.locator('[name=kunci]').input_value();await page.locator('form[data-simpan-luring] button[type=submit]').click();await page.wait_for_url('**/timbangan/transaksi/**');await page.wait_for_load_state('networkidle');id=P.ident(await receipt(key))
      await page.goto(origin+f'/timbangan/tiket/{id}?mode=native');await page.wait_for_load_state('networkidle');await page.locator('[name=berat_kg]').fill('5000');key=await page.locator('[name=kunci]').input_value()
      async def lost(db):await original(db);raise OperationalError('COMMIT',{},OSError('synthetic browser Native external ACK loss'))
      N._commit=lost
      async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{id}')as response:await page.locator('button[value=sementara]').click()
      assert(await response.value).status==503;await page.wait_for_load_state('networkidle');await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==key
      await page.screenshot(path=str(OUT/f'{width}-native-ACK.png'),full_page=True);before=await A.counts();N._commit=original;await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle');assert await A.counts()==before
      fallback=page.locator('noscript a')
      if await fallback.count():await fallback.first.click();await page.wait_for_load_state('networkidle')
      await page.locator('button[value=selesai]').click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle')
      s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1
      await page.screenshot(path=str(OUT/f'{width}-finished.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi?mode=native');await expect(page.locator(f'a[href^="/timbangan/transaksi/{id}"]').first).to_be_visible()
      record('external-nojs-first-draft-ACK-finish-detail-history',width=width,kind=k,shape=shape,stage_audits=[1,1,1])
     except Exception:await page.screenshot(path=str(OUT/f'{width}-failure.png'),full_page=True);(OUT/f'{width}-failure.html').write_text(await page.content());raise
     finally:N._commit=original;await ctx.close()
   finally:await browser.close()
async def queue_recovery():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 for stage,mode,width in [('first','native',390),('draft','react',1280)]:
  os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'if mode=='react'else'0'
  os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old97-{stage}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_plain_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release97-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='4bf49b3a9b411ba7e0212cc0fe2ff7f23e8bac01';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact97 server not ready')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=await b.new_context(viewport={'width':width,'height':844})
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     if stage=='first':
      key=await F.prepare(page,origin,KINDS[0],mode);postpath=F.path(KINDS[0]);button=page.locator('form[data-simpan-luring] button[type=submit]')
     else:
      async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
       A.auth(c);p=await F.payload(c,KINDS[0]);z=await F.post(c,KINDS[0],p);assert z.status_code==200;id=P.ident(z.json())
      await page.goto(origin+f'/timbangan/tiket/{id}');await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      for name,value in [('berat_kg','5000'),('jumlah_karung','200'),('berat_acuan_kg','9900'),('waktu',F.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
      key=await page.locator('[name=kunci]').input_value();postpath=f'/timbangan/tiket/{id}';button=page.locator('button[value=sementara]')
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await A.counts();await ctx.set_offline(True);await button.click()
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
     assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await A.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+postpath)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-native-plain-receipt')is None
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
     assert await page.evaluate('window.__fixtureDocument')==doc
     answer=await receipt(key);id=P.ident(answer);counts=await A.counts()
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
      A.auth(c);body=(await page.evaluate('window.timbanganLuring.antrean()'))[0] # scrubbed sent item has no payload; original server receipt is authoritative
      assert (await c.get(f'/timbangan/transaksi/{id}?mode=native')).status_code==200
     assert await A.counts()==counts
     await page.screenshot(path=str(OUT/f'cutover97-{stage}-{width}.png'),full_page=True)
     await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     if stage=='first':
      await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await page.goto(origin+f'/timbangan/tiket/{id}')
     else:await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=*')
     await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
     for d in await page.locator('form[data-simpan-luring] details').all():
      if not await d.get_attribute('open'):await d.locator('summary').first.click()
     for name,value in [('berat_kg','5000'),('jumlah_karung','200'),('berat_acuan_kg','9900'),('waktu',F.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
     await page.locator('button[value=selesai]').click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*')
     s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_TIMBANG_2')==1
     record('exact97-offline-queue-same-document-cutover',stage=stage,mode=mode,width=width,same_origin_key_document=True,one_ticket=True)
    except Exception:
     await page.screenshot(path=str(OUT/f'cutover97-{stage}-failure.png'),full_page=True);(OUT/f'cutover97-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()


async def recovery():
 if os.getenv('RECOVERY_GROUP')!='plain-draft':await queue_recovery()
 import socket,uvicorn
 from playwright.async_api import async_playwright
 for stage,width in ([('draft',1280)]if os.getenv('RECOVERY_GROUP')=='plain-draft'else[('first',390),('draft',1280)]):
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old97-plain-{stage}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_plain_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release97-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='4bf49b3a9b411ba7e0212cc0fe2ff7f23e8bac01';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact97 server not ready')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=await b.new_context(viewport={'width':width,'height':844},java_script_enabled=False)
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
    try:
     if stage=='first':
      postpath=F.path(KINDS[0]);await page.goto(origin+postpath+'?mode=native');await page.wait_for_load_state('networkidle')
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      await page.locator('select[name=supplier_id]').select_option('1')
      for n,v in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'),('nama_sopir','Sopir sintetis'),('jumlah_karung','200'),('tara_per_karung_kg','0.25'),('berat_acuan_kg','9900')]:await page.locator('[name="'+n+'"]').fill(v)
      button=page.locator('form[data-simpan-luring] button[type=submit]')
     else:
      async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
       A.auth(c);p=await F.payload(c,KINDS[0]);z=await R.V.plain(c,p,kind=KINDS[0]);id=R.V.ident(z)
      postpath=f'/timbangan/tiket/{id}';await page.goto(origin+postpath+'?mode=native');await page.wait_for_load_state('networkidle');await page.locator('[name=berat_kg]').fill('5000')
      assert await page.locator('[name=native_receipt_proof]').count()==0
      button=page.locator('button[value=sementara]')
     key=await page.locator('[name=kunci]').input_value()
     # Keep the exact old document and its issued key/proof; only switch the server.
     old_url=page.url;old.terminate();await asyncio.wait_for(old.wait(),12);old=None
     server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     assert page.url==old_url and await page.locator('[name=kunci]').input_value()==key
     async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+postpath)as pending:await button.click()
     z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-native-plain-receipt')=='v1'and z.headers.get('x-teraflow-plain-incoming-writer')is None
     await page.wait_for_load_state('networkidle');answer=await receipt(key);id=P.ident(answer)
     s=await B.snapshot(id);assert s['audits'].count('SIMPAN_TIMBANG_1')==1 and s['audits'].count('SIMPAN_SEMENTARA')==(stage=='draft')
     await page.screenshot(path=str(OUT/f'cutover97-plain-{stage}-{width}.png'),full_page=True)
     record('exact97-plain-old-form-submits-to-native-receipt-floor',stage=stage,width=width,same_origin_key_proof=True,one_ticket=True)
    except Exception:
     await page.screenshot(path=str(OUT/f'cutover97-plain-{stage}-failure.png'),full_page=True);(OUT/f'cutover97-plain-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()



async def main():
 try:
  await F.seed();await B.rr.mulai()
  phase=os.getenv('SAVE_PHASE','api')
  if phase=='api':await api()
  elif phase=='gates':await gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:raise AssertionError(phase)
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,source_sha256=SOURCE,binary_sha256=BINARY,production=False),indent=2))
 finally:await B.rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
