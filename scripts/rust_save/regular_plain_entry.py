"""One regular plain HTML loop: Rust first/draft and the existing Rust finish."""
import os,sys,asyncio,json,uuid,hashlib
from pathlib import Path
import httpx
from sqlalchemy import text
import native_plain_entry as V
F,B,A,P,N=V.F,V.B,V.A,V.P,V.N
ROOT,OUT,C=V.ROOT,V.OUT,V.C
FLAG='TERAFLOW_RUST_PLAIN_INCOMING'
BINARY=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()
results=[]
def record(case,**facts):
 results.append(dict(case=case,**facts));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,binary_sha256=BINARY,production=False),indent=2))
def same_location(left,right):
 from urllib.parse import urlsplit,parse_qs
 a,b=urlsplit(left),urlsplit(right)
 return (a.scheme,a.netloc,a.path,parse_qs(a.query),a.fragment)==(b.scheme,b.netloc,b.path,parse_qs(b.query),b.fragment)
async def receipt(key):
 async with B.Session()as db:
  item=await db.get(B.TimbanganKiriman,key)
  return json.loads(item.jawaban)if item is not None and item.jawaban is not None else None
async def send(c,p,id=None,k='GABAH_KERING'):
 z=await V.plain(c,p,id,kind=k);assert z.status_code==303 and 'ok='in z.headers.get('location',''),(z.status_code,z.text[:400],dict(z.headers));return z
async def new(c,k='GABAH_KERING',**kw):
 p=await F.payload(c,k,**kw);z=await send(c,p,k=k);return V.ident(z),p,z
async def rollback(id,path,p,answer,**flags):
 f=ROOT/'tools'/f'regular-plain-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,path=path,payload=p,answer=answer,**flags)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/regular_plain_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release96-reader')},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
  out,_=await child.communicate();assert child.returncode==0,out.decode()
 finally:f.unlink(missing_ok=True)
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  # Compare one complete operator flow for every internal commodity.
  for k in F.KINDS:
   os.environ[FLAG]='0';a,p,x=await new(c,k);assert x.headers.get('x-teraflow-first-incoming-writer')is None
   os.environ[FLAG]='1';b,q,y=await new(c,k);assert y.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
   assert await B.snapshot(a)==await B.snapshot(b)
   receipts=[(F.path(k),q,await receipt(q['kunci']))]
   for tmp in [True,False]:
    bodies=[await V.second_payload(c,id,aksi='sementara'if tmp else'selesai')for id in [a,b]]
    os.environ[FLAG]='0';x=await send(c,bodies[0],a);os.environ[FLAG]='1';y=await send(c,bodies[1],b)
    assert y.headers.get('x-teraflow-second-writer')=='laravel-rust'
    if tmp:assert x.headers.get('x-teraflow-second-writer')is None and y.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
    assert await B.snapshot(a)==await B.snapshot(b)
    receipts.append((f'/timbangan/tiket/{b}',bodies[1],await receipt(bodies[1]['kunci'])))
   s=await B.snapshot(b);assert s['status_tiket']=='SELESAI'and s['timbang1_kg']=='15000.0'and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1
   before=await A.counts()
   for path,body,answer in receipts:
    z=await c.post(path,data=body);assert z.status_code==303 and same_location(z.headers['location'],answer['tujuan'])and await A.counts()==before,(path,z.status_code,dict(z.headers),answer)
    await rollback(b,path,body,answer);assert await A.counts()==before and await B.snapshot(b)==s
   record('five-kinds-plain-native96-rust-whole-loop-and96-replay',kind=k,stage_audits=[1,1,1],receipts=3)
  # One intent versus two independent forms before either saves.
  p,q=await F.payload(c,'GABAH_KERING'),await F.payload(c,'GABAH_KERING');before=await A.counts()
  zs=await asyncio.gather(*(send(c,p)for _ in range(4)));id=V.ident(zs[0]);assert len({V.ident(z)for z in zs})==1
  after=await A.counts();assert all(after[k]==before[k]+1 for k in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
  z=await V.plain(c,{**p,'berat_kg':'14000'});assert z.status_code==409 and await A.counts()==after
  other=V.ident(await send(c,q));assert other!=id;before=await A.counts();assert V.ident(await send(c,p))==id and V.ident(await send(c,q))==other and await A.counts()==before
  record('parallel-first-and-independent-valid-intents',parallel=4,two_official_numbers=True,no_third_ticket=True)
  body=await V.draft(c,id);zs=await asyncio.gather(*(send(c,body,id)for _ in range(4)));assert all(V.ident(z)==id for z in zs)
  s=await B.snapshot(id);assert s['audits'].count('SIMPAN_SEMENTARA')==1
  assert(await V.plain(c,{**body,'berat_kg':'5010'},id)).status_code==409 and await B.snapshot(id)==s
  for _ in range(2):fresh=await V.draft(c,id);await send(c,fresh,id)
  assert(await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==3
  record('parallel-draft-conflict-distinct-actions',parallel=4,new_actions_not_merged=True)
  # Original first and second Native writers are forbidden after Rust dispatch.
  for stage in ['first','draft','final']:
   id=None if stage=='first'else(await new(c))[0]
   body=await F.payload(c,'GABAH_KERING')if id is None else await V.second_payload(c,id,aksi='sementara'if stage=='draft'else'selesai')
   original=B.rr._KLIEN.post;first=B.service._simpan_timbang_pertama_native;second=B.service._simpan_timbang_kedua_native
   async def forbid(*a,**kw):raise AssertionError('Native must not write after Rust dispatch')
   async def lost(*a,**kw):
    z=await original(*a,**kw);assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed Rust ACK lost')
   B.rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbid;B.service._simpan_timbang_kedua_native=forbid
   try:z=await V.plain(c,body,id);assert z.status_code==503 and body['kunci']in z.text and 'Coba lagi kiriman yang sama'in z.text
   finally:B.rr._KLIEN.post=original;B.service._simpan_timbang_pertama_native=first;B.service._simpan_timbang_kedua_native=second
   before=await A.counts();z=await send(c,body,id);assert await A.counts()==before;id=V.ident(z);s=await B.snapshot(id);assert s['audits'].count('SIMPAN_TIMBANG_1'if stage=='first'else'SIMPAN_SEMENTARA'if stage=='draft'else'SIMPAN_TIMBANG_2')==1
   record('rust-committed-ACK-no-native-fallback',stage=stage,initial_http=503,replay_http=303)
  # Native96 can save new actions, not just replay Rust results.
  p=await F.payload(c,'GABAH_KERING');await rollback(None,F.path('GABAH_KERING'),p,None,new_intent=True);answer=await receipt(p['kunci']);id=P.ident(answer)
  before=await A.counts();assert V.ident(await send(c,p))==id and await A.counts()==before
  p=await V.draft(c,id);await rollback(id,f'/timbangan/tiket/{id}',p,None,new_intent=True);before=await A.counts();assert V.ident(await send(c,p,id))==id and await A.counts()==before
  record('exact96-new-first-and-draft-native-receipts-replayed-by-new-rust')
  # Invalid uncommitted plain input keeps Native HTML response and can be corrected.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await V.draft(c,id);p['berat_kg']='-1';before=await A.counts()
   z=await V.plain(c,p,id);assert z.status_code==303 and 'err='in z.headers['location']and await A.counts()==before and await receipt(p['kunci'])is None
   p['berat_kg']='15000'if id is None else'5000';await send(c,p,id);record('plain-invalid-native-parser-response-correct-same-key',stage=stage)
  # Cargo/audit/master updates are rolled back as a single Rust unit.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await V.draft(c,id)
   before=await A.counts();numbers=await P.numbers();old=await B.snapshot(id)if id else None;action='SIMPAN_TIMBANG_1'if id is None else'SIMPAN_SEMENTARA'
   async with B.Session()as db:
    await db.execute(text("CREATE FUNCTION fixture_plain_rust_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='"+action+"' THEN RAISE EXCEPTION 'synthetic Rust rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_plain_rust_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_plain_rust_fail()'));await db.commit()
   try:
    z=await V.plain(c,p,id);assert z.status_code==503 and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
    if id:assert await B.snapshot(id)==old
   finally:
    async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_plain_rust_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_plain_rust_fail()'));await db.commit()
   await send(c,p,id);record('plain-rust-atomic-audit-failure-rollback',stage=stage)
  # Existing queue remains JSON and uses its original capabilities.
  for k in ['GABAH_BASAH','BERAS_PK']:
   p=await F.payload(c,k);z=await F.post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-first-incoming-writer')=='laravel-rust'and z.headers.get('x-teraflow-plain-incoming-writer')is None
   id=P.ident(z.json());p=await V.draft(c,id);z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'and z.headers.get('x-teraflow-plain-incoming-writer')is None
   record('queued-first-and-draft-original-JSON-contract',kind=k)
  # Newly typed identities remain one atomic registration in the same loop.
  protected=await B.untouched_tables();id,p,z=await new(c,nomor_polisi='W 789 ZZ',nama_sopir='Sopir baru Rust '+str(C))
  for action in ['sementara','selesai']:await send(c,await V.second_payload(c,id,aksi=action),id)
  s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==1
  # Identity master tables are expected to change; no PF stock/order/receipt may.
  after=await B.untouched_tables()
  for name in ['timbangan_sopir','timbangan_kendaraan','timbangan_nomor']:protected.pop(name,None);after.pop(name,None)
  assert protected==after
  record('plain-new-driver-vehicle-entire-loop-no-PF-effects',external_tables=len(protected))
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if os.getenv('GATE_GROUP','all')!='rest':
   # Missing capability/flag/actual96 sidecar selects the proven Native floor before RPC.
   for stage in ['first','draft']:
    id=None if stage=='first'else(await new(c))[0]
    for gate in ['flag','capability','old96']:
     p=await F.payload(c,'GABAH_KERING')if id is None else await V.draft(c,id);caps=dict(B.rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN']
     if gate=='flag':os.environ[FLAG]='0'
     elif gate=='capability':B.rr._KEMAMPUAN.pop('first_regular_plain_v1'if stage=='first'else'second_regular_plain_draft_v1',None)
     else:await B.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release96-reader');await B.rr.mulai()
     old=B.rr._KLIEN.post;calls=[]
     async def forbid(*a,**kw):calls.append(a[0]);raise AssertionError('Native selection must happen before RPC')
     B.rr._KLIEN.post=forbid
     try:
      z=await send(c,p,id);assert not calls and z.headers.get('x-teraflow-plain-incoming-writer')is None and z.headers.get('x-teraflow-native-plain-receipt')=='v1'
      if id is None:assert(await B.snapshot(V.ident(z)))['audits'].count('SIMPAN_TIMBANG_1')==1
     finally:
      B.rr._KLIEN.post=old;os.environ[FLAG]='1'
      if gate=='old96':await B.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await B.rr.mulai()
      else:B.rr._KEMAMPUAN=caps
     record('new-source-native96-selection-before-dispatch',stage=stage,gate=gate)
   # Backend flags are independent processes. A prepared request is rejected, never retried Native.
   for backend_flag in [FLAG,'TERAFLOW_NATIVE_PLAIN_RECEIPT']:
    id=(await new(c))[0];p=await F.payload(c,'GABAH_KERING');draft=await V.draft(c,id)
    await B.rr.tutup();os.environ[backend_flag]='0';await B.rr.mulai();os.environ[backend_flag]='1'
    try:
     for body,target in [(p,None),(draft,id)]:
      before=await A.counts();z=await V.plain(c,body,target);assert z.status_code==409 and await A.counts()==before and await receipt(body['kunci'])is None,z.text[:300]
      record('independent-backend-flag-holds-new-plain',flag=backend_flag,stage='first'if target is None else'draft',http=409)
    finally:await B.rr.tutup();os.environ[backend_flag]='1';await B.rr.mulai()
  if os.getenv('GATE_GROUP')=='preflight':return
  # Reservation committed empty after preflight is not owned by this new request.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await V.draft(c,id);old=B.rr._KLIEN.post;baseline={}
   async def pending(*a,**kw):
    plan=json.loads(kw['json']['payload'])
    async with B.Session()as db:db.add(B.TimbanganKiriman(kunci=plan['key'],akun_id=101,jalur=plan['path'],sidik=plan['fingerprint']));await db.commit()
    baseline.update(await A.counts());return await old(*a,**kw)
   B.rr._KLIEN.post=pending
   try:z=await V.plain(c,p,id);assert z.status_code==503 and await A.counts()==baseline and await receipt(p['kunci'])is None
   finally:B.rr._KLIEN.post=old
   record('pending-reservation-after-preflight-held-no-write',stage=stage,http=503)
  # Genuine first/draft receipts remain replayable under the gateway rollback flag.
  id,p,z=await new(c);body=await V.draft(c,id);await send(c,body,id);before=await A.counts();os.environ[FLAG]='0'
  try:
   assert V.ident(await send(c,p))==id and V.ident(await send(c,body,id))==id and await A.counts()==before
   fresh=await V.draft(c,id);assert(await send(c,fresh,id)).headers.get('x-teraflow-plain-incoming-writer')is None
  finally:os.environ[FLAG]='1'
  record('gateway-flag-rollback96-replay-and-new-draft-native')
  # A fresh actor may weigh the second stage; another actor cannot replay the first key.
  id,p,z=await new(c);before=await A.counts()
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));assert(await V.plain(admin,p)).status_code==403 and await A.counts()==before
   body=await V.draft(admin,id);z=await send(admin,body,id);assert z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
  async with B.Session()as db:
   t=await db.get(B.TimbanganTransaksi,id);r=await db.get(B.TimbanganKiriman,body['kunci']);assert t.dibuat_oleh_id==101 and t.timbang1_petugas_id==101 and t.timbang2_petugas_id==102 and r.akun_id==102
  record('fresh-second-actor-and-owned-first-receipt')
  # Stale data after preparation is rejected atomically by Rust.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await V.draft(c,id);old=B.rr._KLIEN.post
   async def stale(*a,**kw):
    async with B.Session()as db:
     await db.execute(text("UPDATE suppliers SET status='nonaktif' WHERE id=1")if id is None else text("UPDATE timbangan_transaksi SET status_transaksi='VOID',updated_at=now() WHERE id=:id"),{}if id is None else{'id':id});await db.commit()
    return await old(*a,**kw)
   B.rr._KLIEN.post=stale;before=await A.counts()
   try:z=await V.plain(c,p,id);assert z.status_code in(403,409)and await A.counts()==before and await receipt(p['kunci'])is None
   finally:
    B.rr._KLIEN.post=old
    async with B.Session()as db:
     await db.execute(text("UPDATE suppliers SET status='aktif' WHERE id=1")if id is None else text("UPDATE timbangan_transaksi SET status_transaksi='AKTIF' WHERE id=:id"),{}if id is None else{'id':id});await db.commit()
   record('master-or-ticket-stale-after-preparation',stage=stage,http=z.status_code)
  # Plain Native96 legacy hold is preserved for an unreceipted old committed draft.
  id,_,_=await new(c);p=await V.draft(c,id);p.pop('native_receipt_proof',None)
  async with B.Session()as db:
   actor=await db.get(B.TimbanganAkun,101);t=await db.get(B.TimbanganTransaksi,id)
   await B.service._simpan_timbang_kedua_native(db,akun=actor,kode=t.kode,berat_kg=5000,selesaikan=False)
  before=await A.counts();z=await V.plain(c,p,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'not in z.text and await A.counts()==before and await receipt(p['kunci'])is None
  record('legacy-unknown-ACK-hold-retained-no-fake-receipt')
  # Missing/noncanonical key stays in the established legacy writer.
  for key in ['', 'legacy-'+uuid.uuid4().hex[:20]]:
   p=await F.payload(c,'GABAH_KERING');p['kunci']=key;z=await send(c,p);assert z.headers.get('x-teraflow-plain-incoming-writer')is None and await receipt(key)is None
  record('no-uuid-legacy-not-coerced-or-deduplicated')
  # A browser snapshot changed before submit is held; proof must not be bypassed.
  id,_,_=await new(c);a,b=await V.draft(c,id),await V.draft(c,id);await send(c,a,id);before=await A.counts();z=await V.plain(c,b,id)
  assert z.status_code==409 and await A.counts()==before and await receipt(b['kunci'])is None
  record('stale-native-form-version-held-before-dispatch',http=409)
  # Server timezone cannot change the meaning of the Native form proof.
  dbname=__import__('urllib.parse',fromlist=['urlsplit']).urlsplit(os.environ['DATABASE_URL']).path[1:];assert dbname.replace('_','').isalnum()
  import asyncpg
  owner=await asyncpg.connect(os.environ['DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://'))
  try:
   await owner.execute('ALTER DATABASE "'+dbname+'" SET timezone TO \'Asia/Jakarta\'');await B.engine.dispose()
   id,_,_=await new(c);p=await V.draft(c,id);z=await send(c,p,id);assert z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
  finally:
   await owner.execute('ALTER DATABASE "'+dbname+'" RESET timezone');await owner.close();await B.engine.dispose()
  record('native-form-version-valid-with-non-UTC-database-timezone')
  # The link can appear after gateway preparation. The DAO repeats the read under ticket lock.
  id,_,_=await new(c);source,_,_=await new(c);p=await V.draft(c,id);old=B.rr._KLIEN.post
  async def link(*a,**kw):
   async with B.Session()as db:
    await db.execute(text("INSERT INTO retur_supplier(kode,penerimaan_tiket_id,supplier_id,timbangan_transaksi_id,status,alasan,sumber,kunci,sidik,input_by,waktu) VALUES(:code,:source,1,:id,'diajukan','Fixture sintetis','{}'::json,:key,repeat('a',64),1,now())"),{'code':'RS-FIX-'+uuid.uuid4().hex[:20],'source':id,'id':source,'key':str(uuid.uuid4())});await db.commit()
   return await old(*a,**kw)
  before=await A.counts();B.rr._KLIEN.post=link
  try:z=await V.plain(c,p,id);assert z.status_code==409 and await A.counts()==before and await receipt(p['kunci'])is None
  finally:B.rr._KLIEN.post=old
  fresh=await V.draft(c,id);z=await send(c,fresh,id);assert z.headers.get('x-teraflow-plain-incoming-writer')is None and await receipt(fresh['kunci'])is None
  record('link-race-stale409-then-existing-linked-native-selection',no_new_receipt=True)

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
     original=B.rr._KLIEN.post
     async def lost(*a,**kw):
      z=await original(*a,**kw);assert z.status_code==200;raise httpx.ReadTimeout('synthetic committed Rust browser ACK lost')
     try:
      await page.goto(origin+F.path('GABAH_KERING')+'?mode=native')
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      await page.locator('select[name=supplier_id]').select_option('1')
      for n,v in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'),('nama_sopir','Sopir sintetis'),('jumlah_karung','200'),('tara_per_karung_kg','0.25'),('berat_acuan_kg','9900')]:await page.locator('[name="'+n+'"]').fill(v)
      firstkey=await page.locator('[name=kunci]').input_value()
      if lost_stage=='first':B.rr._KLIEN.post=lost
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+F.path('GABAH_KERING'))as pending:await page.locator('form[data-simpan-luring] button[type=submit]').click()
      z=await pending.value
      if lost_stage=='first':
       assert z.status==503;await page.wait_for_load_state('networkidle');await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==firstkey
       await page.screenshot(path=str(OUT/f'{width}-first-ambiguous.png'),full_page=True);counts=await A.counts();B.rr._KLIEN.post=original
       await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await A.counts()==counts
      else:assert z.status==303 and z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
      await page.wait_for_url('**/timbangan/transaksi/**');await page.wait_for_load_state('networkidle');id=P.ident(await receipt(firstkey))
      await page.goto(origin+f'/timbangan/tiket/{id}?mode=native');await page.wait_for_load_state('networkidle')
      await page.locator('[name=berat_kg]').fill('5000');key=await page.locator('[name=kunci]').input_value();assert await page.locator('[name=native_receipt_proof]').count()==1
      if lost_stage=='draft':B.rr._KLIEN.post=lost
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value=sementara]').click()
      z=await pending.value
      if lost_stage=='draft':
       assert z.status==503;await page.wait_for_load_state('networkidle');await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==key
       await page.screenshot(path=str(OUT/f'{width}-draft-ambiguous.png'),full_page=True);counts=await A.counts();B.rr._KLIEN.post=original
       await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await A.counts()==counts
      else:assert z.status==303 and z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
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
      record('nojs-rust-plain-ACK-recovery-full-loop',width=width,lost_stage=lost_stage,stage_audits=[1,1,1],same_ticket=True)
     except Exception:
      await page.screenshot(path=str(OUT/f'{width}-failure.png'),full_page=True);(OUT/f'{width}-failure.html').write_text(await page.content());raise
     finally:B.rr._KLIEN.post=original;await ctx.close()
   finally:await browser.close()

async def queue_recovery():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 for stage,mode,width in [('first','native',390),('draft','react',1280)]:
  os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'if mode=='react'else'0'
  os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old96-{stage}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/regular_plain_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release96-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='f4101a651434123af132cd8d5b46e46873b11dad';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact96 server not ready')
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
     await page.screenshot(path=str(OUT/f'cutover96-{stage}-{width}.png'),full_page=True)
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
     record('exact96-offline-queue-same-document-cutover',stage=stage,mode=mode,width=width,same_origin_key_document=True,one_ticket=True)
    except Exception:
     await page.screenshot(path=str(OUT/f'cutover96-{stage}-failure.png'),full_page=True);(OUT/f'cutover96-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()


async def recovery():
 await queue_recovery()
 import socket,uvicorn
 from playwright.async_api import async_playwright
 for stage,width in [('first',390),('draft',1280)]:
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old96-plain-{stage}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/regular_plain_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release96-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='f4101a651434123af132cd8d5b46e46873b11dad';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact96 server not ready')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=await b.new_context(viewport={'width':width,'height':844},java_script_enabled=False)
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
    try:
     if stage=='first':
      postpath=F.path('GABAH_KERING');await page.goto(origin+postpath+'?mode=native');await page.wait_for_load_state('networkidle')
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      await page.locator('select[name=supplier_id]').select_option('1')
      for n,v in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'),('nama_sopir','Sopir sintetis'),('jumlah_karung','200'),('tara_per_karung_kg','0.25'),('berat_acuan_kg','9900')]:await page.locator('[name="'+n+'"]').fill(v)
      button=page.locator('form[data-simpan-luring] button[type=submit]')
     else:
      async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
       A.auth(c);p=await F.payload(c,'GABAH_KERING');z=await V.plain(c,p);id=V.ident(z)
      postpath=f'/timbangan/tiket/{id}';await page.goto(origin+postpath+'?mode=native');await page.wait_for_load_state('networkidle');await page.locator('[name=berat_kg]').fill('5000')
      assert await page.locator('[name=native_receipt_proof]').count()==1
      button=page.locator('button[value=sementara]')
     key=await page.locator('[name=kunci]').input_value()
     # Keep the exact old document and its issued key/proof; only switch the server.
     old_url=page.url;old.terminate();await asyncio.wait_for(old.wait(),12);old=None
     server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     assert page.url==old_url and await page.locator('[name=kunci]').input_value()==key
     async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+postpath)as pending:await button.click()
     z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
     await page.wait_for_load_state('networkidle');answer=await receipt(key);id=P.ident(answer)
     s=await B.snapshot(id);assert s['audits'].count('SIMPAN_TIMBANG_1')==1 and s['audits'].count('SIMPAN_SEMENTARA')==(stage=='draft')
     await page.screenshot(path=str(OUT/f'cutover96-plain-{stage}-{width}.png'),full_page=True)
     record('exact96-plain-old-form-submits-to-new-rust',stage=stage,width=width,same_origin_key_proof=True,one_ticket=True)
    except Exception:
     await page.screenshot(path=str(OUT/f'cutover96-plain-{stage}-failure.png'),full_page=True);(OUT/f'cutover96-plain-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()


async def access():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,'GABAH_KERING')if id is None else await V.draft(c,id);before=await A.counts();numbers=await P.numbers()
   token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={B.security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as foreign:
    foreign.cookies.set(B.security.NAMA_COOKIE,token);z=await V.plain(foreign,p,id)
   assert z.status_code in(303,403)and 'ok='not in z.headers.get('location','')and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
   record('plain-foreign-company-cookie-rejected-no-write',stage=stage,http=z.status_code)
   old=B.rr._KLIEN.post
   async def revoked(*a,**kw):
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
    return await old(*a,**kw)
   B.rr._KLIEN.post=revoked
   try:
    z=await V.plain(c,p,id);assert z.status_code==403 and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
   finally:
    B.rr._KLIEN.post=old
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   record('plain-access-revoked-after-plan-rejected-by-rust',stage=stage,http=403)

async def main():
 try:
  await F.seed();await B.rr.mulai();assert B.rr._KEMAMPUAN.get('first_regular_plain_v1')and B.rr._KEMAMPUAN.get('second_regular_plain_draft_v1')
  phase=os.getenv('SAVE_PHASE','api')
  if phase=='api':await api()
  elif phase=='gates':await gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  elif phase=='access':await access()
  else:raise AssertionError(phase)
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,binary_sha256=BINARY,production=False),indent=2))
 finally:await B.rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
