"""Receipt Native plain: independent HTML transport, canonical UUID and one UoW."""
import os,sys,asyncio,json,uuid,re,hashlib
from pathlib import Path
import httpx
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
import first_incoming_entry as F
import partai_append_entry as A
import partai_create_entry as P
B,ROOT,OUT,C=F.B,F.ROOT,F.OUT,F.C
from app.timbangan.barang_masuk.write import native_plain as N
SOURCE_HASH=hashlib.sha256(Path(N.__file__).read_bytes()).hexdigest()
results=[]
def record(case,**facts):
 results.append(dict(case=case,**facts));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,production=False,native_module_sha256=SOURCE_HASH),indent=2))
def ident(z):
 assert z.status_code==303 and 'ok='in z.headers.get('location',''),(z.status_code,z.text[:300],dict(z.headers))
 return int(z.headers['location'].split('?')[0].rsplit('/',1)[1])
async def plain(c,p,id=None,kind='GABAH_KERING'):
 return await c.post(F.path(kind)if id is None else f'/timbangan/tiket/{id}',data=p)
async def receipt(key):
 async with B.Session()as db:
  r=await db.get(B.TimbanganKiriman,key)
  return None if r is None else json.loads(r.jawaban)
async def new(c,k='GABAH_KERING'):
 p=await F.payload(c,k);z=await plain(c,p,kind=k);return ident(z),p,z
async def second_payload(c,id,**kw):
 r=await c.get(f'/timbangan/tiket/{id}?mode=native');assert r.status_code==200
 key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',r.text).group(1)
 p=dict(kunci=key,berat_kg='5000',jumlah_karung='200',tara_per_karung_kg='0.2500',berat_acuan_kg='9900',nomor_acuan='NOTA-SINTETIS',waktu=F.STAMP,catatan='Bukti sintetis',aksi='selesai')
 proof=re.search(r'name="native_receipt_proof" value="([^"]+)"',r.text)
 if proof:p['native_receipt_proof']=proof.group(1)
 return {**p,**kw}
async def draft(c,id,**kw):return await second_payload(c,id,aksi='sementara',**kw)
async def old_replay(id,path,p,answer,mode="queue_replay"):
 f=ROOT/'tools'/f'plain-native95-{C}.json';f.write_text(json.dumps(dict(id=id,path=path,payload=p,answer=answer,mode=mode)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/native_plain_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
  output,_=await child.communicate();assert child.returncode==0,output.decode()
 finally:f.unlink(missing_ok=True)
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if C==41 and os.getenv('API_RESUME')=='post_queue':
   id=await B.ticket();body=await draft(c,id);z=await B.post(c,id,body);assert z.status_code==200
   await api_after_queue(c,id);return
  if C==41 and os.getenv('API_RESUME')=='legacy':
   await api_tail(c);return
  for k in F.KINDS:
   p,q=await F.payload(c,k),await F.payload(c,k)
   x=await plain(c,p,kind=k);a=ident(x);y=await F.post(c,k,q);assert y.status_code==200 and y.headers.get('x-teraflow-first-incoming-writer')=='laravel-rust',y.text;b=P.ident(y.json())
   assert x.headers.get('x-teraflow-native-plain-receipt')=='v1'and await B.snapshot(a)==await B.snapshot(b)
   initial=(await B.snapshot(a))['timbang1_kg']
   for tmp in [True,False]:
    ps=[await second_payload(c,id,aksi='sementara'if tmp else'selesai')for id in [a,b]]
    x=await plain(c,ps[0],a);assert ident(x)==a
    y=await B.post(c,b,ps[1]);assert y.status_code==200,y.text
    assert await B.snapshot(a)==await B.snapshot(b)
   s=await B.snapshot(a);assert s['status_tiket']=='SELESAI'and s['timbang1_kg']==initial and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1
   record('plain-whole-loop-existing-queued-rust-parity',kind=k,one_ticket=True,stage_audits=[1,1,1])
  # Four identical first retries; two real forms are distinct official numbers.
  p,q=await F.payload(c,'GABAH_KERING'),await F.payload(c,'GABAH_KERING');before=await A.counts()
  zs=await asyncio.gather(*(plain(c,p)for _ in range(4)));ids=[ident(z)for z in zs];assert len(set(ids))==1;id=ids[0]
  after=await A.counts();assert all(after[k]==before[k]+1 for k in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
  assert(await plain(c,{**p,'berat_kg':'14000'})).status_code==409 and await A.counts()==after
  second=ident(await plain(c,q));assert id!=second
  before=await A.counts();assert ident(await plain(c,p))==id and ident(await plain(c,q))==second and await A.counts()==before
  record('first-parallel-original-key-conflict-two-independent-intents',parallel=4,two_valid_intents=True,receipts=True)
  # A draft UUID means one action, even on the Native writer.
  p=await draft(c,id);outside=await B.untouched_tables();first=(await B.snapshot(id))['timbang1_kg']
  zs=await asyncio.gather(*(plain(c,p,id)for _ in range(4)));assert all(ident(z)==id for z in zs)
  s=await B.snapshot(id);assert s['audits'].count('SIMPAN_SEMENTARA')==1 and s['status_tiket']=='TERBUKA'and s['timbang1_kg']==first
  assert(await plain(c,{**p,'berat_kg':'5010'},id)).status_code==409 and await B.snapshot(id)==s
  assert await B.untouched_tables()==outside
  record('draft-parallel-conflict-one-audit-receipt',parallel=4,first_and_external_tables_unchanged=True)
  # Both old Rust and old Native queue transport already understand this receipt.
  for path,body,ticket_id in [(F.path('GABAH_KERING'),q,second),(f'/timbangan/tiket/{id}',p,id)]:
   answer=await receipt(body['kunci']);before=await A.counts();z=await c.post(path,data=body,headers=A.headers(body));assert z.status_code==200 and z.json()==answer and await A.counts()==before
   await old_replay(ticket_id,path,body,answer);assert await A.counts()==before
   record('native-receipt-existing-rust-and-exact95-queued-replay',path=path,same_answer=True)
  # Queue->plain is now replay, not a second Native draft audit.
  id=await B.ticket();p=await draft(c,id);z=await B.post(c,id,p);assert z.status_code==200;before=await B.snapshot(id)
  assert ident(await plain(c,p,id))==id and await B.snapshot(id)==before
  record('queued-draft-receipt-plain-replay-no-second-audit',temporary_audits=1)
  await api_after_queue(c,id)


async def api_after_queue(c,id):
  # Same numbers in a genuinely new action must remain two actions.
  p=await draft(c,id);assert ident(await plain(c,p,id))==id
  q=await draft(c,id);assert p['kunci']!=q['kunci'];assert ident(await plain(c,q,id))==id
  s=await B.snapshot(id);assert s['audits'].count('SIMPAN_SEMENTARA')==3
  before=await A.counts()
  for body in [p,q]:assert ident(await plain(c,body,id))==id
  assert await A.counts()==before;record('different-draft-intents-same-value-not-merged',audits=3)
  # Native commit succeeded, acknowledgement failed: no second writer is run.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await draft(c,id)
   original=N._commit
   async def lost(db):
    await original(db)
    raise OperationalError('COMMIT',{},OSError('synthetic acknowledgement lost after commit'))
   N._commit=lost
   try:z=await plain(c,p,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'in z.text,z.text[:300]
   finally:N._commit=original
   answer=await receipt(p['kunci']);assert answer is not None
   before=await A.counts();saved=ident(await plain(c,p,id));assert await A.counts()==before
   assert (await B.snapshot(saved))['audits'].count('SIMPAN_TIMBANG_1'if stage=='first'else'SIMPAN_SEMENTARA')==1
   record('native-commit-ack-lost-same-key-receipt',stage=stage,initial_http=503,retry_http=303,one_audit=True)
  # Flag-off is safe hold for fresh intents and read-only replay for committed ones.
  id,p,z=await new(c);p2=await draft(c,id);assert ident(await plain(c,p2,id))==id
  os.environ[N.FLAG]='0'
  try:
   before=await A.counts();assert ident(await plain(c,p))==id and ident(await plain(c,p2,id))==id and await A.counts()==before
   fresh=await F.payload(c,'GABAH_KERING');fresh2=await draft(c,id)
   for body,target in [(fresh,None),(fresh2,id)]:
    z=await plain(c,body,target);assert z.status_code==503 and body['kunci']in z.text and await A.counts()==before and await receipt(body['kunci'])is None
  finally:os.environ[N.FLAG]='1'
  record('flag-rollback-replay-and-new-intent-hold',same_receipt=True,no_native_double_write=True,schema_downgrade=False)
  # Invalid uncommitted intent rolls back reservation, then corrected key works.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await draft(c,id);p['berat_kg']='-1';before=await A.counts()
   z=await plain(c,p,id);assert z.status_code==303 and 'err='in z.headers['location']and await A.counts()==before and await receipt(p['kunci'])is None
   p['berat_kg']='15000'if id is None else'5000';ident(await plain(c,p,id));record('invalid-rollback-correct-uncommitted-intent',stage=stage)
  # Audit failure rolls back number/ticket/cargo/proc/receipt, including draft.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await draft(c,id)
   before=await A.counts();numbers=await P.numbers();old=await B.snapshot(id)if id else None;action='SIMPAN_TIMBANG_1'if id is None else'SIMPAN_SEMENTARA'
   async with B.Session()as db:
    await db.execute(text("CREATE FUNCTION fixture_plain_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='"+action+"' THEN RAISE EXCEPTION 'synthetic atomic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_plain_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_plain_fail()'));await db.commit()
   try:
    z=await plain(c,p,id);assert z.status_code==303 and 'err='in z.headers['location']and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
    if id:assert await B.snapshot(id)==old
   finally:
    async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_plain_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_plain_fail()'));await db.commit()
   ident(await plain(c,p,id));record('native-whole-uow-audit-failure-rollback',stage=stage,number_receipt_rolled_back=True)
  # Actor and company gates still run on the server.
  id,p,z=await new(c);before=await A.counts()
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));assert(await plain(admin,p)).status_code==403
  assert await A.counts()==before;record('other-author-receipt-denied',http=403)
  from app.timbangan import security
  original=security.klaim_sesi;claim=original()
  try:
   security.klaim_sesi=lambda:{**claim,'company_id':83-C};token=security.buat_token_bersama(11,versi=1)
  finally:security.klaim_sesi=original
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as foreign:
   foreign.cookies.set(security.NAMA_COOKIE,token);z=await plain(foreign,p);assert z.status_code in(303,401,403)and 'ok='not in z.headers.get('location','')
  assert await A.counts()==before;record('foreign-company-session-denied',http=z.status_code)
  await api_tail(c)


async def api_tail(c):
  # No-UUID legacy means its established behavior, not invented idempotency.
  for key in ['', 'legacy-'+uuid.uuid4().hex[:20]]:
   p=await F.payload(c,'GABAH_KERING');p['kunci']=key;z=await plain(c,p);id=ident(z);assert z.headers.get('x-teraflow-native-plain-receipt')is None and await receipt(key)is None
   p2=await draft(c,id);p2['kunci']=key;z=await plain(c,p2,id);assert ident(z)==id and z.headers.get('x-teraflow-native-plain-receipt')is None
  record('legacy-missing-or-nonuuid-retains-native-without-invented-receipt')
  # Actual row-lock race: a different draft is committed while this one waits.
  import asyncpg
  id,p,z=await new(c);body=await draft(c,id)
  owner=await asyncpg.connect(os.environ['DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://'));tr=owner.transaction();await tr.start()
  try:
   await owner.execute('SELECT id FROM timbangan_transaksi WHERE id=$1 FOR UPDATE',id)
   await owner.execute('UPDATE timbangan_transaksi SET timbang2_kg=4990,updated_at=now() WHERE id=$1',id)
   pending=asyncio.create_task(plain(c,body,id));waiting=False
   for _ in range(300):
    await owner.execute('SELECT pg_stat_clear_snapshot()')
    if pending.done():
     early=pending.result();raise AssertionError(('request ended before row-lock',early.status_code,early.text[-500:]))
    waiting=await owner.fetchval("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE pid<>pg_backend_pid() AND wait_event_type='Lock' AND query LIKE 'SELECT id FROM timbangan_transaksi%')")
    if waiting:break
    await asyncio.sleep(.01)
   assert waiting,'native request did not reach real row-lock wait'
   await tr.commit();tr=None;z=await pending;assert z.status_code==409 and await receipt(body['kunci'])is None and (await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==0
  finally:
   if tr:await tr.rollback()
   await owner.close()
  record('real-row-lock-stale-draft-no-partial-receipt',http=409,observed_lock_wait=True)
  # A real #95 plain draft commit lacks key->audit evidence. Do not fabricate it.
  legacy_id,_,_=await new(c);legacy_body=await draft(c,legacy_id);legacy_body.pop('native_receipt_proof',None)
  await old_replay(legacy_id,f'/timbangan/tiket/{legacy_id}',legacy_body,None,mode='legacy_plain')
  before=await B.snapshot(legacy_id);counts=await A.counts();assert before['audits'].count('SIMPAN_SEMENTARA')==1 and await receipt(legacy_body['kunci'])is None
  held=await plain(c,legacy_body,legacy_id);assert held.status_code==503 and 'Coba lagi kiriman yang sama'not in held.text and await B.snapshot(legacy_id)==before and await A.counts()==counts and await receipt(legacy_body['kunci'])is None
  record('exact95-plain-committed-unknown-ack-held-without-invented-receipt',one_original_audit=True,http=503)
  # Browser form version is bound to this key and current snapshot.
  fresh=await draft(c,legacy_id);before=await B.snapshot(legacy_id);counts=await A.counts()
  bad={**fresh,'native_receipt_proof':fresh['native_receipt_proof'][:-1]+('0'if fresh['native_receipt_proof'][-1]!='0'else'1')}
  assert(await plain(c,bad,legacy_id)).status_code==409 and await B.snapshot(legacy_id)==before and await A.counts()==counts
  assert ident(await plain(c,fresh,legacy_id))==legacy_id and (await B.snapshot(legacy_id))['audits'].count('SIMPAN_SEMENTARA')==2
  record('fresh-snapshot-form-required-for-new-draft-after-legacy',tamper_http=409,new_intent_audit=True)
  # Old plain first writes without a receipt remain canonical by their key.
  async with B.Session()as db:
   t=await db.get(B.TimbanganTransaksi,id);oldkey=t.kunci_kiriman
   await db.execute(text('DELETE FROM timbangan_kiriman WHERE kunci=:k'),{'k':oldkey});await db.commit()
  before=await A.counts();z=await plain(c,p);assert ident(z)==id;after=await A.counts();assert after['timbangan_audit']==before['timbangan_audit']and after['timbangan_transaksi']==before['timbangan_transaksi']and after['timbangan_kiriman']==before['timbangan_kiriman']+1
  record('legacy-first-canonical-key-adoption-no-new-measurement-audit')

async def browser():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width,lost_stage in [(390,'first'),(1280,'draft')]:
     ctx=await browser.new_context(viewport={'width':width,'height':844},java_script_enabled=False)
     await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
     await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
     original=N._commit
     async def lost(db):
      await original(db);raise OperationalError('COMMIT',{},OSError('synthetic browser ACK lost'))
     try:
      await page.goto(origin+F.path('GABAH_KERING')+'?mode=native')
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      await page.locator('select[name=supplier_id]').select_option('1')
      for n,v in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'),('nama_sopir','Sopir sintetis'),('jumlah_karung','200'),('tara_per_karung_kg','0.25'),('berat_acuan_kg','9900')]:await page.locator('[name="'+n+'"]').fill(v)
      firstkey=await page.locator('[name=kunci]').input_value()
      if lost_stage=='first':N._commit=lost
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+F.path('GABAH_KERING'))as pending:await page.locator('form[data-simpan-luring] button[type=submit]').click()
      z=await pending.value
      if lost_stage=='first':
       assert z.status==503;await page.wait_for_load_state('networkidle');await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==firstkey
       await page.screenshot(path=str(OUT/f'{width}-first-ambiguous.png'),full_page=True);counts=await A.counts();N._commit=original
       await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await A.counts()==counts
      else:assert z.status==303
      await page.wait_for_url('**/timbangan/transaksi/**');await page.wait_for_load_state('networkidle');id=P.ident(await receipt(firstkey))
      await page.goto(origin+f'/timbangan/tiket/{id}?mode=native');await page.wait_for_load_state('networkidle')
      await page.locator('[name=berat_kg]').fill('5000');key=await page.locator('[name=kunci]').input_value();assert await page.locator('[name=native_receipt_proof]').count()==1
      if lost_stage=='draft':N._commit=lost
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value=sementara]').click()
      z=await pending.value
      if lost_stage=='draft':
       assert z.status==503;await page.wait_for_load_state('networkidle');await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==key
       await page.screenshot(path=str(OUT/f'{width}-draft-ambiguous.png'),full_page=True);counts=await A.counts();N._commit=original
       await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await A.counts()==counts
      else:assert z.status==303
      await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle')
      fallback=page.locator('noscript a')
      if await fallback.count():await fallback.first.click();await page.wait_for_load_state('networkidle')
      await expect(page.locator('form[data-simpan-luring]')).to_be_visible()
      await page.screenshot(path=str(OUT/f'{width}-draft-still-one-ticket.png'),full_page=True)
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value=selesai]').click()
      z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'
      await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle')
      s=await B.snapshot(id);assert s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1
      assert s['status_tiket']=='SELESAI'and s['timbang1_kg']=='15000.0'and s['timbang2_kg']=='5000.0'
      await page.screenshot(path=str(OUT/f'{width}-finished-detail.png'),full_page=True)
      await page.goto(origin+'/timbangan/transaksi?mode=native');await expect(page.locator(f'a[href^="/timbangan/transaksi/{id}"]').first).to_be_visible()
      await page.screenshot(path=str(OUT/f'{width}-history.png'),full_page=True)
      record('nojs-native-receipt-ACK-recovery-full-loop',width=width,lost_stage=lost_stage,stage_audits=[1,1,1],same_ticket=True)
     except Exception:
      await page.screenshot(path=str(OUT/f'{width}-failure.png'),full_page=True);(OUT/f'{width}-failure.html').write_text(await page.content());raise
     finally:N._commit=original;await ctx.close()
    # Existing Rust HTML ambiguity template still works without new optional args.
    await B.plain_html(browser,origin);record('existing-rust-final-html-recovery-template-compatible',width=390)
   finally:await browser.close()

async def recovery():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 for stage,mode,width in [('first','native',390),('draft','react',1280)]:
  os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'if mode=='react'else'0'
  os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old95-{stage}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/native_plain_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno())},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='27052330dec1de393cebe4e4e753744aa38e9ad2';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact95 server not ready')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=await b.new_context(viewport={'width':width,'height':844})
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     if stage=='first':
      key=await F.prepare(page,origin,'GABAH_KERING',mode);postpath=F.path('GABAH_KERING');button=page.locator('form[data-simpan-luring] button[type=submit]')
     else:
      async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
       A.auth(c);p=await F.payload(c,'GABAH_KERING');z=await F.post(c,'GABAH_KERING',p);assert z.status_code==200;id=P.ident(z.json())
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
     await page.screenshot(path=str(OUT/f'cutover95-{stage}-{width}.png'),full_page=True)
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
     record('exact95-offline-queue-same-document-cutover',stage=stage,mode=mode,width=width,same_origin_key_document=True,one_ticket=True)
    except Exception:
     await page.screenshot(path=str(OUT/f'cutover95-{stage}-failure.png'),full_page=True);(OUT/f'cutover95-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()

async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  # Native compatibility remains usable when the Rust process is down.
  await B.rr.tutup()
  try:
   id,p,z=await new(c)
   for action in ['sementara','selesai']:
    body=await second_payload(c,id,aksi=action);z=await plain(c,body,id);assert ident(z)==id and z.headers.get('x-teraflow-native-plain-receipt')=='v1'and z.headers.get('x-teraflow-second-writer')is None
   s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1
   record('native-rollback-floor-whole-loop-with-sidecar-down',stage_audits=[1,1,1],local_receipts=3)
  finally:await B.rr.mulai()
  # A committed empty reservation is not treated as a fresh request.
  p=await F.payload(c,'GABAH_KERING');fp=hashlib.sha256(json.dumps([sorted(p.items(),key=lambda x:x[0]),''],ensure_ascii=False).encode()).hexdigest()
  async with B.Session()as db:db.add(B.TimbanganKiriman(kunci=p['kunci'],akun_id=101,jalur=F.path('GABAH_KERING'),sidik=fp));await db.commit()
  before=await A.counts();z=await plain(c,p);assert z.status_code==503 and await A.counts()==before
  record('existing-pending-receipt-held-no-new-native-write',http=503)
  # All Native identity savepoints remain inside the outer receipt transaction.
  p=await F.payload(c,'GABAH_KERING',nomor_polisi='W 789 ZZ',nama_sopir='Sopir baru fixture '+str(C))
  async def master_counts():
   async with B.Session()as db:return {k:await db.scalar(text('SELECT count(*) FROM '+k))for k in ['timbangan_sopir','timbangan_sopir_alias','timbangan_kendaraan']}
  before=await A.counts();masters=await master_counts()
  async with B.Session()as db:
   await db.execute(text("CREATE FUNCTION fixture_identity_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='SIMPAN_TIMBANG_1' THEN RAISE EXCEPTION 'synthetic identity rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_identity_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_identity_fail()'));await db.commit()
  try:z=await plain(c,p);assert z.status_code==303 and 'err='in z.headers['location']and await A.counts()==before and await master_counts()==masters and await receipt(p['kunci'])is None
  finally:
   async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_identity_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_identity_fail()'));await db.commit()
  id=ident(await plain(c,p));after=await master_counts();assert after['timbangan_sopir']==masters['timbangan_sopir']+1 and after['timbangan_kendaraan']==masters['timbangan_kendaraan']+1 and after['timbangan_sopir_alias']==masters['timbangan_sopir_alias']
  before=await A.counts();assert ident(await plain(c,p))==id and await A.counts()==before
  record('native-new-driver-vehicle-receipt-atomic-rollback',master_registrations=1,alias_not_created=True)
  # Product entitlement revoked after reservation must not commit a receipt.
  p=await F.payload(c,'GABAH_KERING');original=N._reserve;before=await A.counts()
  async def revoke(*args,**kw):
   z=await original(*args,**kw)
   async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   return z
  N._reserve=revoke
  try:
   z=await plain(c,p);assert z.status_code in(303,403)and 'ok='not in z.headers.get('location','')and await A.counts()==before and await receipt(p['kunci'])is None
  finally:
   N._reserve=original
   async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
  record('product-access-revoked-after-reservation-no-partial-write',http=z.status_code)
  # The next shift may save a fresh draft without becoming the ticket owner.
  id,_,_=await new(c)
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));body=await draft(admin,id);z=await plain(admin,body,id);assert ident(z)==id
  async with B.Session()as db:
   t=await db.get(B.TimbanganTransaksi,id);r=await db.get(B.TimbanganKiriman,body['kunci']);assert t.dibuat_oleh_id==101 and t.timbang1_petugas_id==101 and t.timbang2_petugas_id==102 and r.akun_id==102
  record('fresh-second-actor-allowed-with-original-ticket-owner-preserved')
  # A supplier-return source pointer keeps the local integration writer unchanged.
  id,_,_=await new(c);other,_,_=await new(c)
  async with B.Session()as db:
   await db.execute(text("INSERT INTO retur_supplier(kode,penerimaan_tiket_id,supplier_id,timbangan_transaksi_id,status,alasan,sumber,kunci,sidik,input_by,waktu) VALUES(:code,:source,1,:id,'diajukan','Fixture sintetis','{}'::json,:key,repeat('a',64),1,now())"),{'code':'RS-FIX-'+uuid.uuid4().hex[:20],'source':id,'id':other,'key':str(uuid.uuid4())});await db.commit()
  body=await draft(c,id);outside=await B.untouched_tables();z=await plain(c,body,id)
  assert ident(z)==id and z.headers.get('x-teraflow-native-plain-receipt')is None and await receipt(body['kunci'])is None and await B.untouched_tables()==outside
  legacy=await B.payload(c,id,aksi='sementara');z=await plain(c,legacy,id);assert ident(z)==id and z.headers.get('x-teraflow-native-plain-receipt')is None and await receipt(legacy['kunci'])is None and await B.untouched_tables()==outside
  record('linked-supplier-return-source-remains-old-native',no_PF_writes=True,no_new_receipt=True)

async def main():
 try:
  await F.seed();await B.rr.mulai();assert B.rr._KEMAMPUAN.get('second_regular_save_v1')
  phase=os.getenv('SAVE_PHASE','api')
  if phase=='api':await api()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  elif phase=='gates':await gates()
  else:raise AssertionError(phase)
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,binary_unchanged=True,native_module_sha256=SOURCE_HASH),indent=2))
 finally:await B.rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
