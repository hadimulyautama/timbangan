"""Synthetic-only queued manual Transfer identity loop; no live data."""
from transfer_entry import *
import transfer_entry as TR
import driver_identity_entry as D
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
BASE=FLAG;FLAG='TERAFLOW_RUST_TRANSFER_IDENTITAS';results=[]
counts=D.counts
record0=record
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def seed():
 await D.seed()
 from hmu_core import Warehouse,Silo,PenempatanGudang
 async with Session()as db:
  db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang tujuan sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.flush();db.add(Silo(id=3,warehouse_id=2,nama_silo='Silo sintetis',kapasitas_ton=100,status='kosong',jenis_isi='pk',aktif=True));await db.commit()
async def payload(c,driver='new',vehicle='new',target='gudang:2',**opts):
 p=await TR.payload(c,target,vehicle!='none');p['nama_sopir']=D.newname()if driver=='new'else D.ALIAS if driver=='alias'else'Sopir sintetis';p['nomor_polisi']=D.N.plate()if vehicle=='new'else'W 123 UJ'if vehicle=='stored'else'';p.update(opts);return p
async def state(id):
 d=await TR.state(id);t=(await V.raw(id))['ticket'];md=d['process']['metadata_domain'];assert md['nama_sopir']==t['nama_sopir']and md['kendaraan_id']==t['kendaraan_id']and md['nomor_polisi']==t['nomor_polisi']and d['process']['jenis_pemilik']=='pabrik'and d['process']['id_pemilik']is None
 d['nama_sopir']=md['nama_sopir']='canonical-driver'
 if t['nomor_polisi']:
  for k in ['nomor_polisi','kendaraan_id']:d[k]=md[k]='canonical-'+k
  for a in d['audits']:a['ringkasan']=a['ringkasan'].replace(t['nomor_polisi'],'canonical-plate')
 return d
async def rollback(id,path,p,answer):
 f=ROOT/'tools'/f'transfer-identity-replay-{C}.json';f.write_text(json.dumps(dict(id=id,path=path,payload=p,answer=answer)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/transfer_identity_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release92-reader')});assert await child.wait()==0
 finally:f.unlink(missing_ok=True)
async def send(c,p,id=None,native=False,parallel=1):
 return await TR.send(c,p,id,native,parallel)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for driver in ['stored','new','alias']:
   for vehicle in ['none','stored','new']:
    target='silo:3'if vehicle=='new'else'gudang:2'
    p,q=await payload(c,driver,vehicle,target),await payload(c,driver,vehicle,target);q['waktu']=p['waktu'];n=await send(c,p,native=True);z=await send(c,q,parallel=4);a,b=P.ident(n.json()),P.ident(z.json());assert await state(a)==await state(b),(driver,vehicle);initial=(await V.raw(b))['ticket'];assert initial['nama_sopir']==(D.PRIMARY if driver=='alias'else q['nama_sopir']);receipts=[(PATH,q,z.json())]
    for tmp in [True,False]:
     left,right=await second_payload(c,a,tmp),await second_payload(c,b,tmp);await send(c,left,a,native=True);z=await send(c,right,b,parallel=4);assert await state(a)==await state(b),(driver,vehicle,tmp);receipts.append((f'/timbangan/tiket/{b}',right,z.json()))
    raw=await V.raw(b);t=raw['ticket'];assert len(raw['audits'])==3 and not raw['steps']and t['status_tiket']=='SELESAI'and float(t['netto_timbangan_kg'])==10000 and float(t['berat_barang_kg'])==9950 and float(t['total_tara_kg'])==50
    assert all(t[k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','lintasan_transfer','aturan_snapshot','kendaraan_id','nomor_polisi','nama_sopir'])
    before=await counts()
    for path,body,answer in receipts:
     z=await c.post(path,data=body,headers=A.headers(body));assert z.status_code==200 and z.json()==answer and await V.raw(b)==raw and await counts()==before,z.text
     assert(await c.post(path,data={**body,'catatan':'berubah sintetis'},headers=A.headers(body))).status_code==409
     await rollback(b,path,body,answer);assert await counts()==before and await V.raw(b)==raw
    record('transfer-identity-whole-loop-native-parity-parallel-replay-rollback92',driver=driver,vehicle=vehicle,target=target,audits=3,receipts=3)
  for mode in ['identical','distinct','two-actors']:
   p=await payload(c);before=await counts()
   if mode=='identical':ps=[p]*4;zs=await asyncio.gather(*(post(c,x)for x in ps))
   elif mode=='distinct':
    q=await payload(c);q.update({k:p[k]for k in ['nama_sopir','nomor_polisi','waktu']});ps=[p,q];zs=await asyncio.gather(*(post(c,x)for x in ps))
   else:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
     admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));q=await payload(admin);q.update({k:p[k]for k in ['nama_sopir','nomor_polisi','waktu']});q['nama_sopir']=q['nama_sopir'].upper();zs=await asyncio.gather(post(c,p),post(admin,q,**{'x-timbangan-akun':'102'}));assert(await post(admin,p,**{'x-timbangan-akun':'102'})).status_code==403;ps=[p,q]
   assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];after=await counts();n=1 if mode=='identical'else 2;assert len({P.ident(z.json())for z in zs})==n and all(after[k]==before[k]+n for k in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+1 and after['vehicles']==before['vehicles']+1
   if mode!='two-actors':
    for body,z in zip(ps,zs):assert(await post(c,body)).json()==z.json()
   record('transfer-identity-retry-distinct-intents-owned-actors',mode=mode)
  id=None
  for stage in ['first','draft','final']:
   p=await payload(c)if id is None else await second_payload(c,id,stage=='draft');endpoint=FIRST if id is None else SECOND;old=rr._KLIEN.post;native=B.service._simpan_timbang_pertama_native
   async def forbid(*a,**kw):raise AssertionError('No Native after dispatch')
   async def lost(*a,**kw):
    z=await old(*a,**kw)
    if a[0]==endpoint:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic transfer identity committed ACK lost')
    return z
   rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbid
   try:z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=old;B.service._simpan_timbang_pertama_native=native
   before=await counts();z=await send(c,p,id);id=P.ident(z.json());assert await counts()==before;record('transfer-identity-ACK-lost-canonical-retry',stage=stage)
  # Shared DAO changed only the ManualTransfer gate; other modes retain their identity units.
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   p=await D.payload(c,f,k);z=await D.post(c,f,k,p);assert z.status_code==200 and z.headers.get(D.F[f][1])=='laravel-rust',z.text;record('shared-first-identity-other-mode-regression',family=f)
  import once_identity_entry as O
  p=await O.payload(c);z=await O.post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-once-writer')=='laravel-rust';record('once92-identity-regression')
  assert await D.outside()==protected;record('unrelated-stock-orders-PF-receipts-aliases-unchanged',tables=len(protected))
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if not(C==41 and os.getenv('GATE_RESUME')):
   for gate in ['flag','capability','driver-flag','vehicle-flag','old92']:
    p=await payload(c);old=rr._KLIEN.post;caps=dict(rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN'];calls=[]
    if gate=='old92':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release92-reader');await rr.mulai();old=rr._KLIEN.post
    elif gate=='capability':rr._KEMAMPUAN.pop('first_transfer_identity_v1',None)
    else:os.environ[{'flag':FLAG,'driver-flag':D.FLAG,'vehicle-flag':D.N.FLAG}[gate]]='0'
    async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
    rr._KLIEN.post=spy
    try:z=await post(c,p);assert z.status_code==200 and not calls and z.headers.get('x-teraflow-transfer-first-writer')is None,z.text
    finally:
     rr._KLIEN.post=old;rr._KEMAMPUAN=caps
     for f in [FLAG,D.FLAG,D.N.FLAG]:os.environ[f]='1'
     if gate=='old92':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
    record('identity-gate-safe-native-before-dispatch',gate=gate)
   # The extension flag leaves already supported canonical Transfer on Rust.
   os.environ[FLAG]='0'
   try:z=await send(c,await payload(c,'stored','stored'));assert z.status_code==200
   finally:os.environ[FLAG]='1'
   record('legacy-transfer-rust-stays-ready')
   for condition in ['warehouse','silo','access','foreign-company','alias-retarget','driver','vehicle','config']:
    p=await payload(c,'alias'if condition=='alias-retarget'else'stored','stored',target='silo:3');before=await counts();numbers=await P.numbers();old=rr._KLIEN.post;observed=[]
    async def stale(*a,**kw):
     if a[0]==FIRST:
      if condition=='foreign-company':
       h=dict(kw['headers']);claim=json.loads(base64.urlsafe_b64decode(h['x-riwayat-proof']+'='*((-len(h['x-riwayat-proof']))%4)));claim['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');h['x-riwayat-proof']=raw;h['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=h
      else:
       sql={'warehouse':"UPDATE warehouses SET aktif=false WHERE id=2",'silo':"UPDATE silos SET aktif=false WHERE id=3",'access':f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",'alias-retarget':"UPDATE timbangan_sopir_alias SET sopir_id=913",'driver':"UPDATE timbangan_sopir SET nama='Berubah sintetis' WHERE id=910",'vehicle':"UPDATE timbangan_kendaraan SET catatan='Berubah sintetis' WHERE id=920",'config':"INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_jembatan_kg','9000')"}[condition]
       async with Session()as db:await db.execute(text(sql));await db.commit()
      observed.append(await counts())
     return await old(*a,**kw)
    rr._KLIEN.post=stale
    try:z=await post(c,p);assert z.status_code==(403 if condition in ['access','foreign-company']else 409)and await counts()==observed[0]and await P.numbers()==numbers,(condition,z.status_code,z.text)
    finally:
     rr._KLIEN.post=old
     async with Session()as db:
      for sql in ["UPDATE warehouses SET aktif=true WHERE id=2","UPDATE silos SET aktif=true WHERE id=3",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'","UPDATE timbangan_sopir_alias SET sopir_id=911","UPDATE timbangan_sopir SET nama='Sopir sintetis' WHERE id=910","UPDATE timbangan_kendaraan SET catatan='Armada sintetis tersimpan' WHERE id=920","DELETE FROM timbangan_config WHERE kunci='kapasitas_jembatan_kg'"]:await db.execute(text(sql))
      await db.commit()
    assert(await send(c,p)).status_code==200;record('stale-route-identity-config-or-company-held-atomic',condition=condition)
   for table,event in [('timbangan_muatan','INSERT'),('timbangan_audit','INSERT'),('proses_terpadu','INSERT'),('timbangan_kiriman','UPDATE')]:
    p=await payload(c);before=await counts();numbers=await P.numbers()
    async with Session()as db:await db.execute(text("CREATE FUNCTION fixture_identity_fail() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'synthetic rollback'; END$$"));await db.execute(text(f'CREATE TRIGGER fixture_identity_fail BEFORE {event} ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_identity_fail()'));await db.commit()
    try:z=await post(c,p);assert z.status_code==503 and await counts()==before and await P.numbers()==numbers,z.text
    finally:
     async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_identity_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_identity_fail()'));await db.commit()
    assert(await send(c,p)).status_code==200;record('all-identities-number-ticket-audit-receipt-rollback',table=table)
   await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
   try:p=await payload(c);before=await counts();z=await post(c,p);assert z.status_code==409 and await counts()==before,z.text
   finally:await rr.tutup();await rr.mulai()
   z=await send(c,p);before=await counts();await rr.tutup();os.environ[FLAG]='0';await rr.mulai()
   try:assert(await post(c,p)).json()==z.json()and await counts()==before
   finally:os.environ[FLAG]='1';await rr.tutup();await rr.mulai()
   record('backend-extension-off-holds-new-replays-committed')
  # Canonical noqueue/linked/free-text boundaries retain their previous Native dispatch policy.
  p=await payload(c);calls=[];old=rr._KLIEN.post
  async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
  rr._KLIEN.post=spy
  try:
   z=await c.post(PATH,data=p);assert z.status_code==303 and not calls;before=await counts();z=await post(c,p);after=await counts();assert z.status_code==200 and not calls and after['timbangan_kiriman']==before['timbangan_kiriman']+1 and all(v==before[k]for k,v in after.items()if k!='timbangan_kiriman'),(z.status_code,z.text,before,after,calls)
   for opts in [{'lintasan_format':'0','pihak_nama':'Lintasan teks sintetis'},{'transfer_asal':'2'},{'transfer_tujuan':'gudang:1'}]:
    p=await payload(c,**opts);z=await post(c,p);assert not calls and z.headers.get('x-teraflow-transfer-first-writer')is None
  finally:rr._KLIEN.post=old
  record('noqueue-legacy-or-invalid-route-retains-native')
  for field,value in [('berat_kg','nan'),('berat_kg','inf'),('jumlah_karung','1,5'),('tara_lain_kg','bukan-angka')]:
   p=await payload(c,**{field:value});before=await counts();os.environ[BASE]='0';n=await post(c,p);os.environ[BASE]='1';z=await post(c,p);assert z.status_code==n.status_code==422 and await counts()==before,(n.text,z.text);record('parser-reject-no-identities-number-ticket',field=field,value=value)
  # Health advertises the extension independently from existing Transfer and Once.
  from starlette.responses import Response
  from app.timbangan.main import health
  for gate in ['ready','flag','capability']:
   caps=dict(rr._KEMAMPUAN)
   if gate=='flag':os.environ[FLAG]='0'
   elif gate=='capability':rr._KEMAMPUAN.pop('first_transfer_identity_v1',None)
   try:
    r=Response();h=await health(r);assert h['status']=='ok'and h['skema']['selaras']
    assert r.headers['x-teraflow-transfer-identity-writer']==('laravel-rust-ready'if gate=='ready'else'native')and r.headers['x-teraflow-transfer-first-writer']=='laravel-rust-ready'and r.headers['x-teraflow-once-identity-writer']=='laravel-rust-ready'
    record('identity-health-independent-base-and-once',gate=gate)
   finally:os.environ[FLAG]='1';rr._KEMAMPUAN=caps
async def prepare(page,origin,target,plate,mode):
 key=await TR.prepare(page,origin,target,plate,mode)
 await page.locator('[name="nama_sopir"]').fill(D.newname()if target=='gudang:2'else D.ALIAS)
 await page.locator('[name="nomor_polisi"]').fill(D.N.plate()if plate else'')
 return key
async def browser():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for target in ['gudang:2','silo:3']:
     for mode,width,plate in [('native',390,True),('react',390,False),('native',1280,False),('react',1280,True)]:
      index+=1
      if index<=int(os.getenv('UI_SKIP','0')):continue
      os.environ['TERAFLOW_REACT_TRANSFER_UI']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';ctx=await context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=target.replace(':','-')+'-'+mode+'-'+str(width)
      try:
       key=await prepare(page,origin,target,plate,mode);await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-transfer-first-writer')=='laravel-rust';id=P.ident(answer);await finish_ui(page,origin,id,mode);await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True);assert not errors,errors;record('transfer-operator-selection-first-draft-finish-detail-history',target=target,mode=mode,width=width,plate=plate,same_ticket=id,audits=3)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:await ctx.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import socket,uvicorn
 async def build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 # Same loaded document, same origin, same queue/key: old #92 offline intent dispatched after replacement.
 for target,mode,width,stage in [(t,m,w,a)for t,m,w in [('gudang:2','native',390),('silo:3','react',1280)]for a in ['first']]:
  os.environ['TERAFLOW_REACT_TRANSFER_UI']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/('old92-'+mode+'-'+stage+'.log')).open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/transfer_identity_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release92-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='b8ba12b459f0626aa35d48e0903c62cd314bb0b8';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact92 server did not start')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     if stage=='first':key=await prepare(page,origin,target,False,mode);postpath=PATH;button=page.locator('form[data-simpan-luring] button[type="submit"]');initial=None
     else:
      async with httpx.AsyncClient(base_url=origin,trust_env=False)as client:
       A.auth(client);body=await payload(client,target,False);z=await client.post(PATH,data=body,headers=A.headers(body));assert z.status_code==200;id=P.ident(z.json())
      await page.goto(origin+f'/timbangan/tiket/{id}');await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      for name,value in [('berat_kg','5100'if stage=='draft'else'5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
      key=await page.locator('[name="kunci"]').input_value();postpath=f'/timbangan/tiket/{id}';button=page.locator('button[value="'+('sementara'if stage=='draft'else'selesai')+'"]');initial=(await V.raw(id))['ticket']
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();await ctx.set_offline(True);await button.click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+postpath)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-transfer-'+('first'if stage=='first'else'draft'if stage=='draft'else'second')+'-writer')=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc
     if stage=='first':await X.delta(before,await P.counts())
     else:
      raw=await V.raw(id);assert P.ident(answer)==id and len(raw['audits'])==2 and raw['ticket']['status_tiket']==('TERBUKA'if stage=='draft'else'SELESAI')and all(raw['ticket'][k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','lintasan_transfer','aturan_snapshot']);after=await P.counts();assert after['timbangan_transaksi']==before['timbangan_transaksi']and after['timbangan_audit']==before['timbangan_audit']+1 and after['timbangan_kiriman']==before['timbangan_kiriman']+1
     await page.screenshot(path=str(OUT/('cutover92-'+mode+'-'+stage+'.png')),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     if stage=='first':await finish_ui(page,origin,P.ident(answer),mode)
     else:await page.wait_for_url('**'+postpath+'?ok=*'if stage=='draft'else'**/timbangan/transaksi/'+str(id)+'?ok=*')
     record('transfer-exact92-queue-same-tab-cutover',mode=mode,width=width,stage=stage,same_origin_document_key=True)
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()
 # Mobile UI committed first-weigh ACK loss, then retry original queued item.
 os.environ['TERAFLOW_REACT_TRANSFER_UI']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());old=rr._KLIEN.post
   try:
    key=await prepare(page,origin,'silo:3',True,'react');before=await P.counts()
    async def lost(*args,**kw):
     z=await old(*args,**kw)
     if args[0]==FIRST:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic mobile Transfer ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    assert(await pending.value).status==503;rr._KLIEN.post=old;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await X.delta(before,await P.counts());counts=await P.counts()
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    assert(await pending.value).status==200 and await P.counts()==counts;answer=await E.saved_answer(key);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),'react');await page.screenshot(path=str(OUT/'mobile-ACK-recovered-full-loop.png'),full_page=True);record('transfer-mobile-ACK-lost-retry-full-loop',width=390,one_ticket=True)
   finally:rr._KLIEN.post=old;await ctx.close();await b.close()

async def main():
 from app.timbangan import klien_produksi
 old=klien_produksi._minta;writes=[];reads=[]
 async def boundary(*a,**kw):
  if a[0]=='GET':assert not klien_produksi.terkonfigurasi();reads.append(a[1]);return await old(*a,**kw)
  writes.append(a[0]);raise AssertionError('No PadiFlow mutation in manual Transfer')
 klien_produksi._minta=boundary
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_transfer_identity_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='transactions':await transactions()
  elif phase=='gates':await gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:raise AssertionError('Unknown phase')
  assert not writes;record('no-PadiFlow-write',count=0,unconfigured_reads=len(reads))
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:klien_produksi._minta=old;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
