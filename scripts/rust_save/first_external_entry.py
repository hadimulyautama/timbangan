"""Queued regular incoming byproducts: active catalog, existing masters, first through final."""
import os,sys,asyncio,json,uuid,hashlib,base64,hmac,socket,inspect
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
import first_incoming_entry as X
B,ROOT,OUT,C=X.B,X.ROOT,X.OUT,X.C
Session,rr,T=X.Session,X.rr,X.T
KINDS=X.E.KINDS;X.KINDS=KINDS
FLAG='TERAFLOW_RUST_TIMBANG_PERTAMA_HASIL_SAMPING';ENDPOINT=X.ENDPOINT;results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
def catalog_key(k):return 'jenis_hasil_samping:'+k.removesuffix('_MASUK').lower()
async def catalog(k):
 async with Session()as db:return await db.scalar(text('SELECT nilai FROM setelan_pabrik WHERE kunci=:k'),{'k':catalog_key(k)})
async def set_catalog(k,v):
 async with Session()as db:await db.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'k':catalog_key(k),'v':v});await db.commit()
async def payload(c,k,shape='karung',**opts):return await X.payload(c,k,**{'jumlah_karung':'0'if shape=='curah'else'200','tara_per_karung_kg':'0'if shape=='curah'else'0,25',**opts})
async def first(c,k,p,native=False,parallel=1):
 os.environ[FLAG]='0'if native else'1'
 try:zs=await asyncio.gather(*(X.post(c,k,p)for _ in range(parallel)))
 finally:os.environ[FLAG]='1'
 assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs]
 assert(zs[0].headers.get('x-teraflow-first-external-writer')=='laravel-rust')is(not native)
 return zs[0]
async def outside():
 d=await X.P.outside();d.pop('timbangan_pemeriksaan');return d
async def raw(id):return await X.V.raw(id)
async def second(c,id,temporary,shape,native=False):
 p=await B.payload(c,id,aksi='sementara'if temporary else'selesai',berat_kg='5100'if temporary else'5000',jumlah_karung='0'if shape=='curah'else'200',tara_per_karung_kg='0'if shape=='curah'else'0,25',waktu=X.STAMP)
 flag='TERAFLOW_RUST_SIMPAN_SEMENTARA'if temporary else'TERAFLOW_RUST_SIMPAN_KEDUA';os.environ[flag]='0'if native else'1'
 try:z=await B.post(c,id,p)
 finally:os.environ[flag]='1'
 assert z.status_code==200 and (z.headers.get('x-teraflow-second-writer')=='laravel-rust')is(not native),z.text
 return p,z.json()
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  X.A.auth(c)
  for k in KINDS:
   original_catalog=await catalog(k)
   for shape in ['karung','curah']:
    if C==41 and int(os.getenv('API_SKIP','0'))>list(KINDS).index(k)*2+['karung','curah'].index(shape):continue
    await set_catalog(k,json.dumps({**json.loads(original_catalog),'bentuk':shape}));protected=await outside()
    p,q=await payload(c,k,shape),await payload(c,k,shape);a=await first(c,k,p,True);before=await X.P.counts();z=await first(c,k,q,parallel=4);await X.delta(before,await X.P.counts());left,right=X.P.ident(a.json()),X.P.ident(z.json());assert await X.state(left)==await X.state(right)
    t0=await raw(right);assert t0['ticket']['status_tiket']=='TERBUKA'and len(t0['audits'])==1 and not t0['steps'];record('external-first-native-rust-parity-parallel',kind=k,shape=shape,parallel=4,virtual_kind=True)
    for opts in [{'berat_kg':'123,4567','jumlah_karung':'0'if shape=='curah'else'3'},{'berat_kg':'0,0005'},{'catatan':'','nomor_acuan':''}]:
     u,v=await payload(c,k,shape,**opts),await payload(c,k,shape,**opts);n=await first(c,k,u,True);r=await first(c,k,v);assert await X.state(X.P.ident(n.json()))==await X.state(X.P.ident(r.json()));record('external-first-raw-rounding-metadata-parity',kind=k,shape=shape,input=opts)
    for opts in [{'berat_kg':'0'},{'berat_kg':'nan'},{'jumlah_karung':'1,5'}]:
     u=await payload(c,k,shape,**opts);counts=await X.P.counts();numbers=await X.P.numbers();os.environ[FLAG]='0';n=await X.post(c,k,u);os.environ[FLAG]='1';r=await X.post(c,k,u);assert r.status_code==n.status_code==422 and await X.P.counts()==counts and await X.P.numbers()==numbers,(opts,n.text,r.text);record('external-invalid-no-ticket-or-number',kind=k,shape=shape,input=opts)
    # Original snapshots remain authoritative after catalog name/shape/activity changes.
    await set_catalog(k,json.dumps({**json.loads(await catalog(k)),'nama':'Nama katalog berubah','aktif':False,'bentuk':'curah'if shape=='karung'else'karung'}))
    try:
     await second(c,left,True,shape,True);dp,da=await second(c,right,True,shape);assert await X.state(left)==await X.state(right)
     await second(c,left,False,shape,True);fp,fa=await second(c,right,False,shape);assert await X.state(left)==await X.state(right)
     final=await raw(right);t=final['ticket'];assert t['status_tiket']=='SELESAI'and float(t['timbang1_kg'])==15000 and float(t['timbang2_kg'])==5000 and float(t['netto_timbangan_kg'])==10000 and len(final['audits'])==3
     assert all(t[field]==t0['ticket'][field]for field in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','timbang1_waktu_sistem','kendaraan_id','nomor_polisi','nama_sopir','supplier_id','aturan_snapshot'])
     counts=await X.P.counts();numbers=await X.P.numbers()
     for stage,body,answer in [('first',q,z.json()),('draft',dp,da),('final',fp,fa)]:
      r=await X.post(c,k,body)if stage=='first'else await B.post(c,right,body);assert r.status_code==200 and r.json()==answer and await raw(right)==final and await X.P.counts()==counts
      r=await X.post(c,k,{**body,'berat_kg':'1234'})if stage=='first'else await B.post(c,right,{**body,'berat_kg':'1234'});assert r.status_code==409 and await raw(right)==final and await X.P.numbers()==numbers
     record('external-full-loop-frozen-catalog-replay',kind=k,shape=shape,final={f:t[f]for f in ['timbang1_kg','timbang2_kg','netto_timbangan_kg','jumlah_karung','total_tara_kg','berat_barang_kg','berat_acuan_kg','selisih_kg','status_kontrol']},same_ticket=right,local_receipts=3,transaction_audits=3)
    finally:await set_catalog(k,json.dumps({**json.loads(original_catalog),'bentuk':shape}))
    # A committed first request with lost ACK must never fall through to Native.
    u=await payload(c,k,shape);old=rr._KLIEN.post
    async def lost(*args,**kw):
     r=await old(*args,**kw)
     if args[0]==ENDPOINT:assert r.status_code==200,r.text;raise httpx.ReadTimeout('synthetic committed external first ACK lost')
     return r
    rr._KLIEN.post=lost
    try:r=await X.post(c,k,u);assert r.status_code==503,r.text
    finally:rr._KLIEN.post=old
    counts=await X.P.counts();numbers=await X.P.numbers();r=await first(c,k,u);assert await X.P.counts()==counts and await X.P.numbers()==numbers;record('external-first-ACK-lost-same-receipt',kind=k,shape=shape)
    f=ROOT/'tools'/f'external-rollback-{C}.json';f.write_text(json.dumps(dict(id=X.P.ident(r.json()),path=X.path(k),payload=u,answer=r.json())))
    try:child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/first_external_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release83-reader')});assert await child.wait()==0
    finally:f.unlink(missing_ok=True)
    assert await X.P.counts()==counts and await outside()==protected;record('external-exact83-rollback-read-replay-nonunit',kind=k,shape=shape,outside_tables=len(protected),stock_orders_padiflow_receipts_unchanged=True)
   await set_catalog(k,original_catalog)
  # Two independent first intents and the existing internal/Partai writers share the MSK allocator.
  k=KINDS[0];u,v=await payload(c,k),await payload(c,k);a,b=await asyncio.gather(first(c,k,u),first(c,k,v));ids=[X.P.ident(z.json())for z in [a,b]];assert ids[0]!=ids[1];counts=await X.P.counts()
  again=await asyncio.gather(first(c,k,u),first(c,k,v));assert all(z.json()==old.json()for z,old in zip(again,[a,b]))and await X.P.counts()==counts
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(codes))==2;record('external-two-independent-forms-replay-own-ticket',unique_numbers=2)
async def gates():
 from app.timbangan.barang_masuk.write import first as W
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  X.A.auth(c);k=KINDS[-1]
  for label in ['flag','capability']:
   p=await payload(c,k,'curah');old=rr._KLIEN.post;caps=dict(rr._KEMAMPUAN);calls=[]
   async def spy(*args,**kw):
    if args[0]==ENDPOINT:calls.append(args[0])
    return await old(*args,**kw)
   rr._KLIEN.post=spy
   if label=='flag':os.environ[FLAG]='0'
   else:rr._KEMAMPUAN.pop('first_regular_external_v1')
   try:z=await X.post(c,k,p);assert z.status_code==200 and not calls and z.headers.get('x-teraflow-first-external-writer')is None,z.text
   finally:rr._KLIEN.post=old;rr._KEMAMPUAN=caps;os.environ[FLAG]='1'
   record('external-native-before-post',gate=label)
  # Actual old sidecar selects Native for the new scope while still advertising the internal first writer.
  binary=os.environ['TERAFLOW_RUST_BIN'];await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release83-reader');await rr.mulai()
  try:assert rr._KEMAMPUAN.get('first_regular_incoming_v1')is True and rr._KEMAMPUAN.get('first_regular_external_v1')is not True;p=await payload(c,k,'curah');z=await X.post(c,k,p);assert z.status_code==200 and z.headers.get('x-teraflow-first-external-writer')is None,z.text
  finally:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
  record('external-actual83-sidecar-native-selection')
  p=await payload(c,k,'curah');before=await X.P.counts();n=await X.P.numbers();await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
  try:z=await X.post(c,k,p);assert z.status_code==409 and await X.P.counts()==before and await X.P.numbers()==n,z.text
  finally:await rr.tutup();await rr.mulai()
  z=await first(c,k,p);before=await X.P.counts();os.environ[FLAG]='0'
  try:retry=await X.post(c,k,p);assert retry.status_code==200 and retry.json()==z.json()and await X.P.counts()==before
  finally:os.environ[FLAG]='1'
  record('external-backend-flag-off-atomic-and-receipt-replay')
  for field,value in [('nama','Nama berubah'),('bentuk','karung'),('aktif',False)]:
   original=await catalog(k);p=await payload(c,k,'curah');before=await X.P.counts();numbers=await X.P.numbers();old=rr._KLIEN.post
   async def stale(*args,**kw):
    if args[0]==ENDPOINT:await set_catalog(k,json.dumps({**json.loads(original),field:value}))
    return await old(*args,**kw)
   rr._KLIEN.post=stale
   try:z=await X.post(c,k,p);assert z.status_code==409 and await X.P.counts()==before and await X.P.numbers()==numbers,z.text
   finally:rr._KLIEN.post=old;await set_catalog(k,original)
   assert(await X.post(c,k,p)).status_code==200;record('external-catalog-stale-atomic',field=field,http=409)
  for mode in ['inactive','missing']:
   original=await catalog(k)
   if mode=='inactive':await set_catalog(k,json.dumps({**json.loads(original),'aktif':False}))
   else:
    async with Session()as db:await db.execute(text('DELETE FROM setelan_pabrik WHERE kunci=:k'),{'k':catalog_key(k)});await db.commit()
   p=await X.payload(c,k)if mode=='inactive'else {'kunci':str(uuid.uuid4()),'berat_kg':'15000','supplier_id':'1','nomor_polisi':'W 123 UJ','nama_sopir':'Sopir sintetis'};old=rr._KLIEN.post;calls=[]
   async def spy(*args,**kw):
    if args[0]==ENDPOINT:calls.append(args[0])
    return await old(*args,**kw)
   rr._KLIEN.post=spy
   try:z=await X.post(c,k,p);assert not calls and z.headers.get('x-teraflow-first-external-writer')is None
   finally:
    rr._KLIEN.post=old
    async with Session()as db:await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai)VALUES(:k,:v) ON CONFLICT(kunci)DO UPDATE SET nilai=excluded.nilai'),{'k':catalog_key(k),'v':original});await db.commit()
   record('external-inactive-missing-catalog-native-boundary',mode=mode,http=z.status_code)
  # A new local kind override appearing after a virtual preflight invalidates its null-row snapshot.
  p=await payload(c,k,'curah');before=await X.P.counts();old=rr._KLIEN.post
  async def new_override(*args,**kw):
   if args[0]==ENDPOINT:
    from app.timbangan.models import TimbanganJenis
    async with Session()as db:
     base=await db.scalar(select(TimbanganJenis).where(TimbanganJenis.kode=='BROKEN_MASUK'));vals={col.name:getattr(base,col.name)for col in base.__table__.columns if col.name not in ('id','kode')};db.add(TimbanganJenis(id=990,kode=k,**vals));await db.commit()
   return await old(*args,**kw)
  rr._KLIEN.post=new_override
  try:z=await X.post(c,k,p);assert z.status_code==409 and await X.P.counts()==before,z.text
  finally:
   rr._KLIEN.post=old
   async with Session()as db:await db.execute(text('DELETE FROM timbangan_jenis WHERE id=990'));await db.commit()
  record('external-virtual-kind-override-stale',http=409)
  for fault in ['cargo','audit']:
   p=await payload(c,k,'curah');before=await X.P.counts();numbers=await X.P.numbers();table='timbangan_muatan'if fault=='cargo'else'timbangan_audit'
   async with Session()as db:await db.execute(text("CREATE FUNCTION fixture_fail_external() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic external rollback'; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_fail_external BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_fail_external()'));await db.commit()
   try:z=await X.post(c,k,p);assert z.status_code==503 and await X.P.counts()==before and await X.P.numbers()==numbers,z.text
   finally:
    async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_fail_external ON {table}'));await db.execute(text('DROP FUNCTION fixture_fail_external()'));await db.commit()
   assert(await X.post(c,k,p)).status_code==200;record('external-whole-unit-rollback',point=fault)
  p=await payload(c,k,'curah');before=await X.P.counts();z=await X.post(c,k,p,**{'x-timbangan-akun':'102'});assert z.status_code==403 and await X.P.counts()==before;record('external-queue-actor-rejected',http=403)
  p=await payload(c,k,'curah');before=await X.P.counts();old=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]==ENDPOINT:
    headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
   return await old(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await X.post(c,k,p);assert z.status_code==403 and await X.P.counts()==before,z.text
  finally:rr._KLIEN.post=old
  record('external-foreign-company-rejected',http=403)
  p=await payload(c,k,'curah');old=rr._KLIEN.post;calls=[]
  async def spy_noqueue(*args,**kw):
   if args[0]==ENDPOINT:calls.append(args[0])
   return await old(*args,**kw)
  rr._KLIEN.post=spy_noqueue
  try:
   z=await c.post(X.path(k),data=p);assert z.status_code==303 and not calls;before=await X.P.counts();z=await X.post(c,k,p);assert z.status_code==200 and not calls and (await X.P.counts())['timbangan_transaksi']==before['timbangan_transaksi']and(await X.P.counts())['timbangan_audit']==before['timbangan_audit'],z.text
  finally:rr._KLIEN.post=old
  record('external-noqueue-native-and-existing-key-replay')
  os.environ[FLAG]='0'
  try:p=await X.payload(c,'GABAH_BASAH');z=await X.post(c,'GABAH_BASAH',p);assert z.status_code==200 and z.headers.get('x-teraflow-first-incoming-writer')=='laravel-rust',z.text
  finally:os.environ[FLAG]='1'
  record('external-flag-independent-internal-first')
async def prepare(page,origin,k,mode):
 from playwright.async_api import expect
 shape=json.loads(await catalog(k))['bentuk'];await page.goto(origin+'/timbangan/pilih/MASUK');await page.locator('a[href="'+X.path(k)+'"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0)
 for d in await page.locator('form[data-simpan-luring] details').all():
  if not await d.get_attribute('open'):await d.locator('summary').first.click()
 if mode=='react':await page.locator('#inbound-supplier').fill('Pemasok sintetis');await page.get_by_role('option',name='Pemasok sintetis',exact=False).click()
 else:await page.locator('select[name="supplier_id"]').select_option('1')
 fields=[('berat_kg','15000'),('nomor_polisi','W 123 UJ'),('nama_sopir','Sopir sintetis'),('nomor_acuan','NOTA-SINTETIS'),('berat_acuan_kg','9900'),('catatan','Catatan sintetis'),('waktu',X.STAMP)]
 if shape=='karung':fields += [('jumlah_karung','200'),('tara_per_karung_kg','0,25')]
 else:await expect(page.locator('[name="jumlah_karung"]')).to_have_count(0);await expect(page.locator('[name="tara_per_karung_kg"]')).to_have_count(0)
 for name,value in fields:await page.locator('[name="'+name+'"]').fill(value)
 return await page.locator('[name="kunci"]').input_value()
async def finish_ui(page,origin,id,shape):
 from playwright.async_api import expect
 initial=(await raw(id))['ticket'];await page.locator(f'a[href="/timbangan/tiket/{id}"]').click()
 for temporary in [True,False]:
  await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible()
  for d in await page.locator('form[data-simpan-luring] details').all():
   if not await d.get_attribute('open'):await d.locator('summary').first.click()
  fields=[('berat_kg','5100'if temporary else'5000'),('waktu',X.STAMP),('berat_acuan_kg','9900'),('nomor_acuan','NOTA-SINTETIS')]
  if shape=='karung':fields += [('jumlah_karung','200'),('tara_per_karung_kg','0,25')]
  else:await expect(page.locator('[name="jumlah_karung"]')).to_have_count(0)
  for name,value in fields:await page.locator('[name="'+name+'"]').fill(value)
  key=await page.locator('[name="kunci"]').input_value()
  async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="'+('sementara'if temporary else'selesai')+'"]').click()
  z=await pending.value;answer=await X.E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'and X.P.ident(answer)==id
  await page.wait_for_url('**/timbangan/'+('tiket/'if temporary else'transaksi/')+str(id)+'?ok=*');d=await raw(id);assert d['ticket']['status_tiket']==('TERBUKA'if temporary else'SELESAI')and len(d['audits'])==(2 if temporary else 3)
 d=await raw(id);assert all(d['ticket'][field]==initial[field]for field in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','kendaraan_id','supplier_id','aturan_snapshot'])and float(d['ticket']['netto_timbangan_kg'])==10000
 await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
async def browser():
 from playwright.async_api import async_playwright
 async with X.A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for k in KINDS:
     shape=json.loads(await catalog(k))['bentuk']
     for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
      index+=1
      if index<=int(os.getenv('UI_SKIP','0')):continue
      os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'if mode=='react'else'0';ctx=await b.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
      try:
       key=await prepare(page,origin,k,mode);before=await X.P.counts();await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-first-form.png'),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+X.path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;answer=await X.E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-first-external-writer')=='laravel-rust';await X.delta(before,await X.P.counts());id=X.P.ident(answer);await X.check_open(page,origin,id);await finish_ui(page,origin,id,shape);await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-final-history.png'),full_page=True);assert not errors,errors;record('external-operator-first-draft-final-detail-history',kind=k,shape=shape,mode=mode,width=width,same_ticket=id,transaction_audits=3)
      except Exception:await page.screenshot(path=str(OUT/f'{k}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{k}-{mode}-{width}-failure.html').write_text(await page.content());raise
      finally:await ctx.close()
   finally:await b.close()
async def recovery():
 X.prepare=prepare;X.record=record
 # Retain the user-facing recovery button; only select the new curah fixture.
 src=inspect.getsource(X.ack_browser).replace('k=KINDS[2]','k=KINDS[-1]').replace("'x-teraflow-first-incoming-writer'","'x-teraflow-first-external-writer'")
 exec(compile(src,'<external ACK UI>','exec'),X.__dict__);await X.ack_browser()
 # An exact83 form is queued before update; the same document sends after cutover, then completes the loop.
 X.finish_ui=finish_ui
 src=inspect.getsource(X.old_queue_cutover).replace("[(KINDS[0],'native',390),(KINDS[2],'react',390),(KINDS[3],'native',1280),(KINDS[4],'react',1280)]","[(KINDS[0],'native',390),(KINDS[-1],'react',1280)]").replace('first_incoming_rollback.py','first_external_rollback.py').replace('release82-reader','release83-reader').replace('1b62b91b35170ff78f5dd90462512f89a0de8aff','5ac59671ea8410b3162187d2936ec744c48a8a06').replace('old82-','old83-').replace('old82 did not start','old83 did not start').replace("'x-teraflow-first-incoming-writer'","'x-teraflow-first-external-writer'").replace("record('exact82-first-offline-same-tab-cutover'","await finish_ui(page,origin,P.ident(data),'karung'if k==KINDS[0]else'curah');record('exact83-external-first-offline-full-loop-cutover'")
 exec(compile(src,'<external exact83 cutover>','exec'),X.__dict__);await X.old_queue_cutover()

async def local_rule_override():
 from app.timbangan.models import TimbanganJenis
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  X.A.auth(c);k=KINDS[-1]
  # Catalog is curah, but an existing local rule retains Native's priority over the shared shape.
  async with Session()as db:
   base=await db.scalar(select(TimbanganJenis).where(TimbanganJenis.kode=='BROKEN_MASUK'));vals={col.name:getattr(base,col.name)for col in base.__table__.columns if col.name not in ('id','kode')};db.add(TimbanganJenis(id=990,kode=k,**vals));await db.commit()
  u,v=await payload(c,k,'karung'),await payload(c,k,'karung');a,b=await first(c,k,u,True),await first(c,k,v);left,right=X.P.ident(a.json()),X.P.ident(b.json());assert await X.state(left)==await X.state(right)
  for temporary in [True,False]:await second(c,left,temporary,'karung',True);await second(c,right,temporary,'karung');assert await X.state(left)==await X.state(right)
  d=await raw(right);rule=json.loads(d['ticket']['aturan_snapshot']);assert rule['sumber_tara']=='TETAP'and d['ticket']['status_tiket']=='SELESAI'and len(d['audits'])==3
  record('external-existing-local-rule-retains-native-priority',kind=k,catalog_shape='curah',ticket_rule='TETAP',same_ticket=right,parity=True)

async def main():
 try:
  await X.seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_regular_external_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='gates':await gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  elif phase=='override':await local_rule_override()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
