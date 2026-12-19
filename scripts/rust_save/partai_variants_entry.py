"""Four built-in incoming temporary-create variants; shared writer proofs are reused."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
import partai_create_entry as P
import partai_append_entry as A
import partai_add_finish_entry as F
B,ROOT,OUT,C=P.B,P.ROOT,P.OUT,P.C
Session,rr,T=P.Session,P.rr,P.T
KINDS=('GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK');FLAG='TERAFLOW_RUST_PARTAI_BUAT_VARIAN';ENDPOINT=P.ENDPOINT;results=[]
def path(k):return f'/timbangan/partai/{k}/baru'
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def payload(c,k,**opts):
 z=await c.get(path(k)+'?mode=native');assert z.status_code==200,z.text[:150];key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',z.text).group(1)
 return {'kunci':key,'supplier_id':'1','berat_kg':'12,345','jumlah_karung':'','aksi':'sementara',**opts}
async def post(c,k,p,**h):return await c.post(path(k),data=p,headers=A.headers(p,**h))
async def state(id):
 d=await A.state(id)
 async with Session()as db:
  t=await db.get(T,id);assert t.jenis_kode in (*KINDS,'GABAH_BASAH')and t.arah=='MASUK'and t.cara_timbang=='PARTAI'and t.status_tiket=='TERBUKA'and not t.jasa and t.supplier_id==1 and t.pelanggan_id is None
  d['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah))for a in(await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
 return d
async def raw(id):
 async with Session()as db:return json.loads(await db.scalar(text("SELECT jsonb_build_object('ticket',to_jsonb(t),'steps',(SELECT jsonb_agg(to_jsonb(s)ORDER BY id)FROM timbangan_penimbangan s WHERE transaksi_id=t.id),'cargo',(SELECT jsonb_agg(to_jsonb(m)ORDER BY id)FROM timbangan_muatan m WHERE transaksi_id=t.id),'audits',(SELECT jsonb_agg(to_jsonb(a)ORDER BY id)FROM timbangan_audit a WHERE entitas_id=t.kode))::text FROM timbangan_transaksi t WHERE id=:id"),{'id':id}))
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat()
  # Broken's name is read from the shared catalog; the weighing rule remains TeraFlow-owned.
  catalog={'kode':'broken','nama':'Broken sintetis bersama','bentuk':'karung','aktif':True}
  async with Session()as db:await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai)VALUES('jenis_hasil_samping:broken',:v)"),{'v':json.dumps(catalog)});await db.commit()
  for k in KINDS:
   for opts in [{},{'berat_kg':'0,0005','jumlah_karung':'3'},{'berat_kg':'123,4567','jumlah_karung':'0'}]:
    p,q=await payload(c,k,**opts),await payload(c,k,**opts);os.environ[FLAG]='0';x=await post(c,k,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,k,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-create-writer')=='laravel-rust',(k,x.text,y.text)
    left,right=await state(P.ident(x.json())),await state(P.ident(y.json()));assert left==right,(k,opts,left,right);assert x.json()['pesan']==y.json()['pesan'];rule=json.loads(right['aturan_snapshot']);assert rule['kode']==k and len(right['steps'])==len(right['audits'])==1
    record('native-rust-variant-parity',kind=k,input=opts,rule_tara=rule['sumber_tara'],rule_threshold=rule['ambang_nilai'],all_fields_cargo_reading_audit_process_equal=True)
   for opts in [{'berat_kg':'501'},{'berat_kg':'nan'},{'jumlah_karung':'-1'},{'jumlah_karung':'1,5'}]:
    p=await payload(c,k,**opts);before=await P.counts();n=await P.numbers();z=await post(c,k,p);assert z.status_code==422 and await P.counts()==before and await P.numbers()==n,(k,opts,z.text);record('variant-invalid-input-no-write',kind=k,input=opts)
   p=await payload(c,k);before=await P.counts();zs=await asyncio.gather(*(post(c,k,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];await P.assert_delta(before,await P.counts());after=await P.counts();assert (await post(c,k,{**p,'berat_kg':'13'})).status_code==409 and await P.counts()==after;record('variant-identical-parallel-and-payload-conflict',kind=k,parallel=4,one_ticket_audit=True)
   p,q=await payload(c,k),await payload(c,k);zs=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 for z in zs)and P.ident(zs[0].json())!=P.ident(zs[1].json());before=await P.counts();n=await P.numbers();retry=await asyncio.gather(post(c,k,p),post(c,k,q));assert all(z.status_code==200 and z.json()==first.json()for z,first in zip(retry,zs))and await P.counts()==before and await P.numbers()==n;record('two-variant-forms-before-save-distinct-intents',kind=k,no_third_ticket=True)
   # Missing new capability and disabled variant flag both select Native before dispatch.
   for gate in ['capability','flag']:
    p=await payload(c,k);oldcaps=dict(rr._KEMAMPUAN);original=rr._KLIEN.post;calls=[]
    async def spy(*a,**kw):
     if a[0]==ENDPOINT:calls.append(a[0])
     return await original(*a,**kw)
    rr._KLIEN.post=spy
    if gate=='capability':rr._KEMAMPUAN.pop('partai_create_regular_v2')
    else:os.environ[FLAG]='0'
    try:z=await post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-create-writer')is None and not calls,z.text
    finally:rr._KLIEN.post=original;rr._KEMAMPUAN=oldcaps;os.environ[FLAG]='1'
    record('variant-old-capability-or-flag-native-before-dispatch',kind=k,gate=gate)
   p=await payload(c,k);original=rr._KLIEN.post
   async def lost(*a,**kw):
    z=await original(*a,**kw)
    if a[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK loss')
    return z
   rr._KLIEN.post=lost
   try:z=await post(c,k,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=original
   before=await P.counts();n=await P.numbers();z=await post(c,k,p);assert z.status_code==200 and await P.counts()==before and await P.numbers()==n;record('variant-ack-loss-retry-canonical',kind=k)
   id=P.ident(z.json());f=ROOT/'tools'/f'variants-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,path=path(k),payload=p,answer=z.json())))
   try:
    proc=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_variants_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release77-reader')});assert await proc.wait()==0
   finally:f.unlink(missing_ok=True)
   assert await P.counts()==before;record('exact77-native-replay-new-variant-receipt',kind=k)
   # A failure after ticket/reading creation must roll back the same shared unit.
   p=await payload(c,k);before=await P.counts();n=await P.numbers()
   async with Session()as db:
    await db.execute(text("CREATE FUNCTION fixture_fail_variant() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='SIMPAN_TIMBANG_1' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_variant()'));await db.commit()
   try:z=await post(c,k,p);assert z.status_code==503 and await P.counts()==before and await P.numbers()==n,z.text
   finally:
    async with Session()as db:await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_variant()'));await db.commit()
   assert (await post(c,k,p)).status_code==200;record('variant-atomic-rollback',kind=k)
   p=await payload(c,k);protected=await P.outside();z=await post(c,k,p);assert z.status_code==200 and await P.outside()==protected;record('variant-stock-orders-shared-contract-unchanged',kind=k,outside_tables=len(protected))
   # Existing#74/#76 can extend/close the new ticket; initial intent replay never erases later readings.
   original_answer=z.json();id=P.ident(original_answer);first=(await raw(id))['steps'][0];add=await A.payload(c,id,berat_kg='20');assert (await A.post(c,id,add)).status_code==200
   close=await A.payload(c,id,berat_kg='7,5',jumlah_karung='3',aksi='selesai');assert (await A.post(c,id,close)).status_code==200;d=await raw(id);assert d['ticket']['status_tiket']=='SELESAI'and len(d['steps'])==3 and len(d['audits'])==4 and d['steps'][0]==first
   before=await P.counts();z=await post(c,k,p);assert z.status_code==200 and z.json()==original_answer and await raw(id)==d and await P.counts()==before;record('variant-create-append74-close76-initial-replay',kind=k,three_readings_four_canonical_audits=True)
  # One company counter covers all five legitimate commodity intents without fuzzy merging.
  kinds=('GABAH_BASAH',*KINDS);ps=[await payload(c,k)for k in kinds];zs=await asyncio.gather(*(post(c,k,p)for k,p in zip(kinds,ps)));assert all(z.status_code==200 for z in zs);ids=[P.ident(z.json())for z in zs]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(ids))==len(set(codes))==5;record('shared-official-number-series-across-five-commodities',unique_tickets=5,unique_numbers=5)
  before=await P.counts();assert (await post(c,'BERAS_PK',ps[1])).status_code==409 and await P.counts()==before;record('same-intent-cannot-be-rebound-to-another-commodity',http=409)
  # Catalog renaming between plan and write is observable, never silently mixed.
  p=await payload(c,'BROKEN_MASUK');before=await P.counts();original=rr._KLIEN.post
  async def stale_catalog(*a,**kw):
   if a[0]==ENDPOINT:
    async with Session()as db:await db.execute(text("UPDATE setelan_pabrik SET nilai=:v WHERE kunci='jenis_hasil_samping:broken'"),{'v':json.dumps({**catalog,'nama':'Nama sintetis baru'})});await db.commit()
    P.resign(kw)
   return await original(*a,**kw)
  rr._KLIEN.post=stale_catalog
  try:z=await post(c,'BROKEN_MASUK',p);assert z.status_code==409 and await P.counts()==before,z.text
  finally:rr._KLIEN.post=original
  z=await post(c,'BROKEN_MASUK',p);assert z.status_code==200,z.text
  async with Session()as db:rule=json.loads((await db.get(T,P.ident(z.json()))).aturan_snapshot);assert rule['nama']=='Nama sintetis baru' and rule['tara_tetap_kg']==.07
  record('broken-shared-name-stale409-retry-fresh-name-same-weighing-rule')
  p=await payload(c,'BERAS_PK');before=await P.counts();original=rr._KLIEN.post
  async def foreign(*a,**kw):
   if a[0]==ENDPOINT:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((4-len(raw)%4)%4)));claim['company_id']=C+1;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await original(*a,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,'BERAS_PK',p);assert z.status_code==403 and await P.counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('variant-foreign-company-rejected',http=403)
async def browser_flow():
 P.state=state;P.record=lambda case,**kw:record(case,kind=current[0],**kw);current=['']
 for k in KINDS:
  current[0]=k;P.PATH=path(k);P.OUT=OUT/k;P.OUT.mkdir(parents=True,exist_ok=True);await P.browser_flow()
async def ack_browser():
 P.state=state;P.PATH=path('BERAS_PK');P.record=record;P.OUT=OUT;await P.ack_browser()

async def old_queue_cutover():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def candidate_build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 for k,mode,width in [('GABAH_KERING','native',390),('BERAS_PK','react',1280),('BROKEN_MASUK','native',1280),('BERAS_MASUK','react',390)]:
  P.PATH=path(k);os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'cutover-old77-{k}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_variants_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release77-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='d8b830c2219eaf821bc19caef134e065141f1f85';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old77 did not start')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844});await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
    try:
     key=await P.browser_prepare(page,origin,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();protected=await P.outside();await ctx.set_offline(True);await page.locator('button[value="sementara"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;data=await z.json();assert z.status==200 and z.headers.get('x-teraflow-partai-create-writer')=='laravel-rust'and data['kunci']==key,(z.status,data);id=P.ident(data);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await P.outside()==protected;await P.assert_delta(before,await P.counts());assert len((await state(id))['audits'])==1;await page.screenshot(path=str(OUT/f'cutover-{k}-{mode}-{width}.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await P.check_result(page,origin,id);record('exact77-variant-offline-same-tab-cutover',kind=k,mode=mode,width=width,same_origin_document_key=True,one_open_ticket_number_audit=True,local_source_binary_not_extracted_image=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()

async def exclusions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for k,opts in [('BERAS_PK',{'aksi':'selesai','jumlah_karung':'3'}),('BROKEN_MASUK',{'berat_kg':['10','20']})]:
   p=await payload(c,k,**opts);z=await post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-create-writer')is None,(k,z.text);record('variant-direct-finish-or-multi-input-stays-native',kind=k,input=opts)

async def main():
 try:
  await A.seed();await rr.mulai();assert rr._KEMAMPUAN.get('partai_create_regular_v2')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='browser':await browser_flow()
  elif phase=='exclusions':await exclusions()
  elif phase=='recovery':await ack_browser();await old_queue_cutover()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
