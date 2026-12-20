"""Transfer second-form UI delta; disposable loopback company databases only."""
from transfer_identity_entry import *
import transfer_identity_entry as I
import partai_plain_entry as PP
from urllib.parse import urlencode
from app.timbangan.timbang_kedua.business import services as UI
from app.timbangan.timbang_kedua.presentation import controllers as UC
FLAG_UI='TERAFLOW_REACT_TIMBANG_KEDUA_TRANSFER';results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,production=False),indent=2))
async def dto(c,id,**headers):
 z=await c.get(f'/timbangan/api/v1/timbang-kedua/{id}',headers=headers);assert z.status_code==200,(z.status_code,z.text);return z.json()
async def create(c,target='gudang:2',plate=True):
 z=await I.send(c,await I.payload(c,'alias','new'if plate else'none',target));return P.ident(z.json())
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for target in('gudang:2','silo:3'):
   id=await create(c,target);initial=await V.raw(id);before=await counts();d=await dto(c,id);f=d['formulir'];assert f['arah']=='TRANSFER'and not f['jasa']and f['transfer']=={k:initial['ticket']['lintasan_transfer'][k]['nama']for k in('asal','tujuan')}and f['values']['tara_per_karung_kg']=='0.2500'and f['values']['berat_kg']==''and f['values']['jumlah_karung']=='200',f
   native=await c.get(f'/timbangan/tiket/{id}?mode=native');react=await c.get(f'/timbangan/tiket/{id}');assert react.headers.get('x-teraflow-frontend')=='react-timbang-kedua-v1' and native.headers.get('x-teraflow-frontend')!='react-timbang-kedua-v1'
   assert f['action']==f'/timbangan/tiket/{id}'and f['preview']==f['action']+'/pratinjau'and await counts()==before and await V.raw(id)==initial
   async with Session()as db:await db.execute(text("UPDATE warehouses SET aktif=false,nama_gudang='Master baru' WHERE id=2"));await db.execute(text("UPDATE silos SET aktif=false,nama_silo='Silo baru' WHERE id=3"));await db.commit()
   try:assert(await dto(c,id))['formulir']['transfer']==f['transfer']
   finally:
    async with Session()as db:await db.execute(text("UPDATE warehouses SET aktif=true,nama_gudang='Gudang tujuan sintetis' WHERE id=2"));await db.execute(text("UPDATE silos SET aktif=true,nama_silo='Silo sintetis' WHERE id=3"));await db.commit()
   pv=await c.post(f['preview'],data=dict(berat_kg='5000',jumlah_karung='200',tara_per_karung_kg='0.2500'),headers={'X-TeraFlow-Scope':d['scope']});assert pv.status_code==200 and pv.json()['tersedia']and not pv.json()['pembanding']and await counts()==before and await V.raw(id)==initial,pv.text
   for stage in('draft','final'):
    d=await dto(c,id);f=d['formulir'];body={k:v for k,v in f['values'].items()if k not in('nomor_acuan','berat_acuan_kg')};body.update(kunci=f['kunci'],berat_kg='5100'if stage=='draft'else'5000',aksi='sementara'if stage=='draft'else'selesai');body['waktu']=X.STAMP
    replies=await asyncio.gather(*(B.post(c,id,body)for _ in range(3)));assert all(z.status_code==200 and z.json()==replies[0].json()for z in replies);assert replies[0].headers.get('x-teraflow-transfer-'+('draft'if stage=='draft'else'second')+'-writer')=='laravel-rust'
    raw=await V.raw(id);n=await counts();assert(await B.post(c,id,body)).json()==replies[0].json()and await counts()==n and await V.raw(id)==raw
   raw=await V.raw(id);assert len(raw['audits'])==3 and float(raw['ticket']['berat_barang_kg'])==9950 and float(raw['ticket']['netto_timbangan_kg'])==10000 and float(raw['ticket']['total_tara_kg'])==50
   assert all(raw['ticket'][k]==initial['ticket'][k]for k in('id','kode','timbang1_kg','timbang1_waktu','nama_sopir','kendaraan_id','lintasan_transfer','aturan_snapshot'))
   assert(await dto(c,id))['formulir']is None;record('projection-frozen-route-preview-readonly-UI-fields-parallel-existing-writer',target=target,audits=3,goods=9950)
  id=await create(c,plate=False);raw=await V.raw(id)
  for gate in('flag','global','missing-dist'):
   olddist=UC.DIST
   if gate=='flag':os.environ[FLAG_UI]='0'
   elif gate=='global':os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='0'
   else:UC.DIST=ROOT/'tools/no-frontend-fixture'
   try:
    z=await c.get(f'/timbangan/tiket/{id}');assert z.status_code==200 and z.headers.get('x-teraflow-frontend')!='react-timbang-kedua-v1'
    if gate=='flag':assert(await dto(c,id))['formulir']is None
   finally:UC.DIST=olddist;os.environ[FLAG_UI]='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
   assert await V.raw(id)==raw;record('UI-gate-keeps-same-Native-form-and-ticket',gate=gate)
  for field,value in [('status_tiket','DITUTUP_PAKSA'),('status_transaksi','VOID'),('terkunci',True),('lintasan_transfer',None),('purchase_batch_id',123)]:
   async with Session()as db:
    t=await db.get(T,id);old=getattr(t,field);setattr(t,field,value)
    # Optional legacy purchase linkage can be modeled without inserting an external row.
    if field=='purchase_batch_id':assert not UI.supported(t);await db.rollback()
    else:
     await db.commit()
     try:assert(await dto(c,id))['formulir']is None
     finally:setattr(t,field,old);await db.commit()
   record('closed-void-locked-legacy-linked-remain-Native',field=field)
  assert(await c.get(f'/timbangan/api/v1/timbang-kedua/{id}',headers={'X-TeraFlow-Scope':'wrong-company'})).status_code==409
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as anon:assert(await anon.get(f'/timbangan/api/v1/timbang-kedua/{id}')).status_code in(303,401)
  from app.timbangan.main import health
  from starlette.responses import Response
  for value in('0','1'):
   os.environ[FLAG_UI]=value;r=Response();await health(r);assert r.headers['x-teraflow-second-transfer-ui']==('react-ready'if value=='1'else'native')
  record('scope-session-and-independent-health-flag')
  # GET proof guard: PostgreSQL must still provide and verify the real proof.
  id,p,z=await PP.new(c);p2=await PP.continuation(c,id,weights=['3','3']);assert p2.get('native_receipt_proof')
  before=await counts();await PP.saved(c,'GABAH_BASAH',p2,id);after=await counts();assert after['timbangan_audit']==before['timbangan_audit']+1 and after['timbangan_penimbangan']==before['timbangan_penimbangan']+2
  assert PP.N.ident(await PP.post(c,'GABAH_BASAH',p2,id))==id and await counts()==after;record('Partai-PostgreSQL-real-proof-and-retry-one-append-audit')
  assert await D.outside()==protected;record('unrelated-stock-orders-PadiFlow-receipts-invariant',tables=len(protected))
async def ready_second(page,origin,id,react=True):
 from playwright.async_api import expect
 await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
 await expect(page.locator('#root')).to_have_count(1 if react else 0);await expect(page.locator('#pembuka')).not_to_be_visible()
 if react:
  await expect(page.get_by_role('region',name='Lintasan transfer tersimpan')).to_be_visible();assert await page.locator('[name=nomor_acuan]').count()==0
  assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
 for d in await page.locator('form[data-simpan-luring] details').all():
  if await d.get_attribute('open') is None:await d.locator('summary').first.click()
async def fill_second(page,stage):
 for name,value in [('berat_kg','5100'if stage=='draft'else'5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
async def save_ui(page,origin,id,stage,lost=False):
 from playwright.async_api import expect
 key=await page.locator('[name=kunci]').input_value();old=rr._KLIEN.post
 async def loss(*a,**kw):
  z=await old(*a,**kw)
  if a[0]==SECOND:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic second Transfer ACK lost')
  return z
 if lost:rr._KLIEN.post=loss
 try:
  async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="'+('sementara'if stage=='draft'else'selesai')+'"]').click()
  z=await pending.value
 finally:rr._KLIEN.post=old
 if lost:
  assert z.status==503;before=await counts();await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible()
  async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{id}')as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
  z=await pending.value;assert await counts()==before
  await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
 answer=await E.saved_answer(key);assert z.status==200 and P.ident(answer)==id and z.headers.get('x-teraflow-transfer-'+('draft'if stage=='draft'else'second')+'-writer')=='laravel-rust'
 await page.wait_for_url('**/timbangan/'+('tiket/'if stage=='draft'else'transaksi/')+str(id)+'?ok=*');return key
async def browser():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width,target,plate in[(390,'gudang:2',False),(1280,'silo:3',True)]:
     ctx=await TR.context(browser,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     try:
      key=await I.prepare(page,origin,target,plate,'react')
      async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
      assert(await pending.value).status==200;id=P.ident(await E.saved_answer(key));await X.check_open(page,origin,id);await page.locator(f'a[href="/timbangan/tiket/{id}"]').click();await ready_second(page,origin,id)
      await page.get_by_role('button',name='ⓘ Panduan',exact=True).click();await expect(page.locator('dialog')).to_be_visible();await page.get_by_role('button',name='Tutup panduan').click();await expect(page.get_by_role('button',name='ⓘ Panduan',exact=True)).to_be_focused()
      initial=(await V.raw(id))['ticket']
      for stage in('draft','final'):
       await ready_second(page,origin,id);await fill_second(page,stage);await expect(page.locator('[data-fw-hasil]')).to_contain_text('Berat barang');await page.screenshot(path=str(OUT/f'transfer-{width}-{stage}-preview.png'),full_page=True);await save_ui(page,origin,id,stage,lost=width==390 and stage=='draft')
      raw=await V.raw(id);assert len(raw['audits'])==3 and raw['ticket']['status_tiket']=='SELESAI'and float(raw['ticket']['berat_barang_kg'])==9950
      assert all(raw['ticket'][k]==initial[k]for k in('id','kode','timbang1_kg','lintasan_transfer','nama_sopir','kendaraan_id'))
      await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await page.screenshot(path=str(OUT/f'transfer-{width}-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);await page.screenshot(path=str(OUT/f'transfer-{width}-history.png'),full_page=True);assert not errors,errors
      record('operator-first-active-React-second-preview-draft-finish-detail-history',width=width,target=target,plate=plate,same_ticket=id,audits=3,ACK_lost=width==390)
     except Exception:
      await page.screenshot(path=str(OUT/f'failure-{width}.png'),full_page=True);(OUT/f'failure-{width}.html').write_text(await page.content());raise
     finally:await ctx.close()
   finally:await browser.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import socket,uvicorn
 # Exact source #104 and its old asset set, same already-loaded Native second tab.
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/'exact104.log').open('w')
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:A.auth(c);id=await create(c,'silo:3',False)
 try:
  old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/transfer_second_ui_legacy.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno())},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
  async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
   for _ in range(200):
    try:
     z=await probe.get('/__fixture_build')
     if z.status_code==200:assert z.json()['commit']=='ba788ba2b6d2b9e20d77121db230178a419bc75b';break
    except httpx.HTTPError:pass
    assert old.returncode is None;await asyncio.sleep(.05)
   else:raise AssertionError('Exact104 did not start')
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await TR.context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
   try:
    await page.goto(origin+f'/timbangan/tiket/{id}');await ready_second(page,origin,id,False);await fill_second(page,'draft');key=await page.locator('[name=kunci]').input_value();doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();await ctx.set_offline(True);await page.locator('button[value=sementara]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert await counts()==before
    old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
    while not server.started:await asyncio.sleep(.02)
    async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{id}')as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
    z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-transfer-draft-writer')=='laravel-rust'and P.ident(await E.saved_answer(key))==id;assert await page.evaluate('window.__fixtureDocument')==doc
    await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await ready_second(page,origin,id);await fill_second(page,'final');await save_ui(page,origin,id,'final');raw=await V.raw(id);assert len(raw['audits'])==3 and raw['ticket']['status_tiket']=='SELESAI';await page.screenshot(path=str(OUT/'exact104-old-tab-cutover-new-React-detail.png'),full_page=True);record('exact104-Native-queue-same-origin-document-key-cutover-completes-in-React',width=390,audits=3)
   finally:await ctx.close();await b.close()
 finally:
  if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
  if server:server.should_exit=True
  if task:await task
  log.close();sock.close()
async def compatibility():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside();id=await create(c);raw=await V.raw(id)
  await rr.tutup()
  try:assert(await dto(c,id))['formulir']['arah']=='TRANSFER'and await V.raw(id)==raw
  finally:await rr.mulai()
  record('Rust-form-reader-unavailable-keeps-Native-policy-readonly')
  from app.timbangan.barang_masuk.write import native_plain as NP
  old=NP._linked
  async def linked(db,ident):assert ident==id;return True
  NP._linked=linked
  try:assert(await dto(c,id))['formulir']is None and (await c.get(f'/timbangan/tiket/{id}')).headers.get('x-teraflow-frontend')!='react-timbang-kedua-v1'
  finally:NP._linked=old
  assert await V.raw(id)==raw;record('authoritative-linked-policy-keeps-Native-no-mutation')
  for stage in('draft','final'):
   f=(await dto(c,id))['formulir'];body={k:v for k,v in f['values'].items()if k not in('nomor_acuan','berat_acuan_kg')};body.update(kunci=f['kunci'],berat_kg='5000',waktu=X.STAMP,aksi='sementara'if stage=='draft'else'selesai')
   z=await B.post(c,id,body);assert z.status_code==200,z.text;before=await counts();raw=await V.raw(id)
   file=ROOT/'tools'/f'ui104-replay-{C}.json';file.write_text(json.dumps(dict(payload=body,id=id,path=f'/timbangan/tiket/{id}',headers=A.headers(body))))
   try:
    child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/transfer_second_ui_legacy.py'),env={**os.environ,'LEGACY_PAYLOAD':str(file)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);data,_=await child.communicate();assert child.returncode==0,data.decode();answer=json.loads(data.decode().split('RESULT=')[-1]);assert answer['id']==id and answer['receipt']==z.json()
   finally:file.unlink(missing_ok=True)
   assert await counts()==before and await V.raw(id)==raw;record('exact104-source-replays-React-fields-and-canonical-receipt',stage=stage)
  assert await D.outside()==protected;record('compatibility-no-stock-order-PF-effect')
async def main():
 from app.timbangan import klien_produksi
 old=klien_produksi._minta;writes=[]
 async def boundary(*a,**kw):
  if a[0]!='GET':writes.append(a[0]);raise AssertionError('No PadiFlow write')
  assert not klien_produksi.terkonfigurasi();return await old(*a,**kw)
 klien_produksi._minta=boundary
 try:
  os.environ['TERAFLOW_REACT_TRANSFER_UI']='1';os.environ[FLAG_UI]='1'
  await I.seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_transfer_identity_v1')
  phase=os.getenv('SAVE_PHASE','api');assert phase in('api','browser','recovery','compatibility')
  await {'api':api,'browser':browser,'recovery':recovery,'compatibility':compatibility}[phase]();assert not writes
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:klien_produksi._minta=old;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
