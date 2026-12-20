"""Manual customer/supplier Return second React UI; owned loopback fixtures only."""
from transfer_second_ui_entry import *
import return_incoming_entry as RI
import return_outgoing_entry as RO
from app.timbangan.timbang_kedua.business import services as UI
FLAG_UI='TERAFLOW_REACT_TIMBANG_KEDUA_RETUR';FAMILIES={'RETUR_MASUK':RI,'RETUR_KELUAR':RO};results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,production=False),indent=2))
async def create_return(c,direction):
 R=FAMILIES[direction];p=await R.payload(c,'alias','new');z=await R.send(c,p);return P.ident(z.json())
def body(f,direction,stage):
 p={k:v for k,v in f['values'].items()if k!='tara_per_karung_kg'};p.update(kunci=f['kunci'],waktu=X.STAMP,aksi='sementara'if stage=='draft'else'selesai',berat_kg=('5100'if stage=='draft'else'5000')if direction=='RETUR_MASUK'else('14900'if stage=='draft'else'15000'));return p
async def replay105(c,id,p,answer):
 file=ROOT/'tools'/f'return-UI105-replay-{C}.json';file.write_text(json.dumps(dict(payload=p,id=id,path=f'/timbangan/tiket/{id}',headers=A.headers(p))))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/return_second_ui_legacy.py'),env={**os.environ,'LEGACY_PAYLOAD':str(file)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);data,_=await child.communicate();assert child.returncode==0,data.decode();r=json.loads(data.decode().split('RESULT=')[-1]);assert r['id']==id and r['receipt']==answer
 finally:file.unlink(missing_ok=True)
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for direction in FAMILIES:
   id=await create_return(c,direction);initial=await V.raw(id);n=await counts();d=await dto(c,id);f=d['formulir'];assert f['arah']==direction and not f['jasa']and f['values']['tara_per_karung_kg']=='0.0000'and f['values']['berat_kg']==''and f['values']['jumlah_karung']=='200'and 'transfer'not in f
   assert f['pihak']==('Pemilik sintetis 1'if direction=='RETUR_MASUK'else'Pemasok sintetis')and f['nama_sopir']==D.PRIMARY
   assert(await c.get(f'/timbangan/tiket/{id}')).headers.get('x-teraflow-frontend')=='react-timbang-kedua-v1'and(await c.get(f'/timbangan/tiket/{id}?mode=native')).headers.get('x-teraflow-frontend')!='react-timbang-kedua-v1'
   source=f['pihak'];table,col=('pelanggan','nama_pelanggan')if direction=='RETUR_MASUK'else('suppliers','nama_supplier')
   # Saved owner id stays fixed; the display follows its current authoritative name.
   async with Session()as db:await db.execute(text(f"UPDATE {table} SET {col}='Nama master baru' WHERE id=1"));await db.commit()
   try:assert(await dto(c,id))['formulir']['pihak']=='Nama master baru'
   finally:
    async with Session()as db:await db.execute(text(f'UPDATE {table} SET {col}=:name WHERE id=1'),{'name':source});await db.commit()
   assert await counts()==n and await V.raw(id)==initial
   pv=await c.post(f['preview'],data=dict(berat_kg='5000'if direction=='RETUR_MASUK'else'15000',jumlah_karung='200',berat_acuan_kg='10000',nomor_acuan='SURAT-SINTETIS'),headers={'X-TeraFlow-Scope':d['scope']});assert pv.status_code==200 and pv.json()['tersedia']and pv.json()['pembanding']and pv.json()['nilai']['Potongan tara']=='0 kg'and await counts()==n and await V.raw(id)==initial,pv.text
   for stage in('draft','final'):
    f=(await dto(c,id))['formulir'];p=body(f,direction,stage);answers=await asyncio.gather(*(B.post(c,id,p)for _ in range(3)));assert all(z.status_code==200 and z.json()==answers[0].json()for z in answers),[(z.status_code,z.text)for z in answers]
    assert answers[0].headers.get('x-teraflow-return-'+('incoming'if direction=='RETUR_MASUK'else'outgoing')+'-'+('draft'if stage=='draft'else'second')+'-writer')=='laravel-rust'
    raw=await V.raw(id);n=await counts();assert(await B.post(c,id,p)).json()==answers[0].json()and await V.raw(id)==raw and await counts()==n
    await replay105(c,id,p,answers[0].json());assert await V.raw(id)==raw and await counts()==n
   t=raw['ticket'];assert t['status_tiket']=='SELESAI'and len(raw['audits'])==3 and float(t['netto_timbangan_kg'])==10000 and float(t['berat_barang_kg'])==10000 and float(t['total_tara_kg'])==0
   assert all(t[k]==initial['ticket'][k]for k in('id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','aturan_snapshot','nama_sopir','kendaraan_id','supplier_id','pelanggan_id'))
   assert(await dto(c,id))['formulir']is None;record('both-return-directions-UI-fields-preview-parallel-retry-exact105-rollback',direction=direction,audits=3,netto=10000,tara=0)
   id=await create_return(c,direction);raw=await V.raw(id)
   for gate in('flag','global','missing-assets','reader-down'):
    olddist=UC.DIST
    if gate=='flag':os.environ[FLAG_UI]='0'
    elif gate=='global':os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='0'
    elif gate=='missing-assets':UC.DIST=ROOT/'tools/no-dist-fixture'
    else:await rr.tutup()
    try:
     z=await c.get(f'/timbangan/tiket/{id}');assert z.status_code==200
     if gate=='reader-down':assert(await dto(c,id))['formulir']['arah']==direction
     else:assert z.headers.get('x-teraflow-frontend')!='react-timbang-kedua-v1'
    finally:
     UC.DIST=olddist;os.environ[FLAG_UI]='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
     if gate=='reader-down':await rr.mulai()
    assert await V.raw(id)==raw;record('return-UI-safe-fallback-readonly',direction=direction,gate=gate)
   assert(await c.get(f'/timbangan/api/v1/timbang-kedua/{id}',headers={'X-TeraFlow-Scope':'wrong-company'})).status_code==409
   for field,value in [('terkunci',True),('status_transaksi','VOID'),('status_tiket','DITUTUP_PAKSA'),('pengiriman_snapshot',{})]:
    async with Session()as db:
     t=await db.get(T,id);old=getattr(t,field);setattr(t,field,value);await db.commit()
     try:assert(await dto(c,id))['formulir']is None
     finally:setattr(t,field,old);await db.commit()
   record('return-status-scope-and-linked-snapshot-conservative',direction=direction)
  assert await D.outside()==protected;record('143-unrelated-tables-stock-orders-PF-receipts-invariant',tables=len(protected))
  from app.timbangan.main import health
  from starlette.responses import Response
  for value in('0','1'):
   os.environ[FLAG_UI]=value;r=Response();await health(r);assert r.headers['x-teraflow-second-return-ui']==('react-ready'if value=='1'else'native')and r.headers['x-teraflow-second-transfer-ui']=='react-ready'
  record('return-readiness-independent-Transfer-and-writers')
async def linked():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for kind in('customer-detail','supplier-ticket','supplier-source'):
   direction='RETUR_MASUK'if kind=='customer-detail'else'RETUR_KELUAR';id=await create_return(c,direction);source=await RO.source_ticket(c)if direction=='RETUR_KELUAR'else None
   async with Session()as db:
    if kind=='customer-detail':await db.execute(text("INSERT INTO retur_rincian(timbangan_transaksi_id,muatan,input_by,wajib_manual) VALUES(:id,'[]'::json,1,false)"),{'id':id})
    else:
     rec=await RO.link_header(db,id,source)
     if kind=='supplier-source':await db.execute(text('UPDATE retur_supplier SET timbangan_transaksi_id=NULL,penerimaan_tiket_id=:id WHERE id=:rec'),{'id':id,'rec':rec})
    await db.commit()
   before=await counts();raw=await V.raw(id);outside=await D.outside();assert(await dto(c,id))['formulir']is None
   z=await c.get(f'/timbangan/tiket/{id}');assert z.status_code==200 and z.headers.get('x-teraflow-frontend')!='react-timbang-kedua-v1'and 'name="kunci"'in z.text
   assert await counts()==before and await V.raw(id)==raw and await D.outside()==outside;record('real-linked-return-pointer-keeps-Native-readonly-no-callback',kind=kind)
async def prepare_first(page,origin,direction):
 from playwright.async_api import expect
 R=FAMILIES[direction];await page.goto(origin+'/timbangan/pilih/'+direction);await page.locator('a[href="'+R.PATH+'"]').click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#root')).to_have_count(1)
 for d in await page.locator('form[data-simpan-luring] details').all():
  if await d.get_attribute('open')is None:await d.locator('summary').first.click()
 name='Pemilik sintetis 1'if direction=='RETUR_MASUK'else'Pemasok sintetis';await page.locator('#inbound-supplier').fill(name);await page.get_by_role('option',name=name,exact=False).click()
 for name,value in [('berat_kg','15000'if direction=='RETUR_MASUK'else'5000'),('nomor_polisi',D.N.plate()),('nama_sopir',D.ALIAS),('jumlah_karung','200'),('berat_acuan_kg','10000'),('nomor_acuan','SURAT-SINTETIS'),('waktu',X.STAMP),('catatan','Catatan retur sintetis')]:
  field=page.locator('[name="'+name+'"]')
  if await field.count():await field.fill(value)
 return await page.locator('[name=kunci]').input_value()
async def ready(page,react=True):
 from playwright.async_api import expect
 await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#root')).to_have_count(1 if react else 0)
 for d in await page.locator('form[data-simpan-luring] details').all():
  if await d.get_attribute('open')is None:await d.locator('summary').first.click()
 assert await page.locator('[name=tara_per_karung_kg]').count()==0
 assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
async def fill_return(page,direction,stage):
 for name,value in [('berat_kg',('5100'if stage=='draft'else'5000')if direction=='RETUR_MASUK'else('14900'if stage=='draft'else'15000')),('jumlah_karung','200'),('berat_acuan_kg','10000'),('nomor_acuan','SURAT-SINTETIS'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
async def save_return(page,origin,id,direction,stage,lost=False):
 from playwright.async_api import expect
 key=await page.locator('[name=kunci]').input_value();old=rr._KLIEN.post
 async def loss(*a,**kw):
  z=await old(*a,**kw)
  if a[0]=='/api/v1/timbang-kedua/simpan':assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic Return second ACK lost')
  return z
 if lost:rr._KLIEN.post=loss
 try:
  async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="'+('sementara'if stage=='draft'else'selesai')+'"]').click()
  z=await pending.value
 finally:rr._KLIEN.post=old
 if lost:
  assert z.status==503;before=await counts();await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible()
  async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{id}')as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
  z=await pending.value;assert await counts()==before;await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
 answer=await E.saved_answer(key);assert z.status==200 and P.ident(answer)==id and z.headers.get('x-teraflow-return-'+('incoming'if direction=='RETUR_MASUK'else'outgoing')+'-'+('draft'if stage=='draft'else'second')+'-writer')=='laravel-rust'
 await page.wait_for_url('**/timbangan/'+('tiket/'if stage=='draft'else'transaksi/')+str(id)+'?ok=*')
async def browser():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for direction in FAMILIES:
     for width in(390,1280):
      if os.getenv('UI_ONLY')and os.environ['UI_ONLY']!=direction+'-'+str(width):continue
      ctx=await TR.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=direction+'-'+str(width)
      try:
       key=await prepare_first(page,origin,direction)
       async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+FAMILIES[direction].PATH)as pending:await page.locator('form[data-simpan-luring] button[type=submit]').click()
       assert(await pending.value).status==200;id=P.ident(await E.saved_answer(key));await X.check_open(page,origin,id);await page.locator(f'a[href="/timbangan/tiket/{id}"]').click();await ready(page)
       await expect(page.get_by_text('Timbang pertama · '+('bermuatan'if direction=='RETUR_MASUK'else'kosong'),exact=True)).to_be_visible();await page.get_by_role('button',name='ⓘ Panduan',exact=True).click();await expect(page.locator('dialog')).to_contain_text('Retur tidak memakai potongan tara kemasan.');await page.get_by_role('button',name='Tutup panduan').click();initial=(await V.raw(id))['ticket']
       for stage in('draft','final'):
        await ready(page);await fill_return(page,direction,stage);await expect(page.locator('[data-fw-hasil]')).to_contain_text('Berat barang');await page.screenshot(path=str(OUT/f'{label}-{stage}-preview.png'),full_page=True);await save_return(page,origin,id,direction,stage,lost=width==390 and stage=='draft')
       raw=await V.raw(id);assert len(raw['audits'])==3 and raw['ticket']['status_tiket']=='SELESAI'and float(raw['ticket']['berat_barang_kg'])==10000 and float(raw['ticket']['total_tara_kg'])==0
       assert all(raw['ticket'][k]==initial[k]for k in('id','kode','timbang1_kg','nama_sopir','kendaraan_id','pelanggan_id','supplier_id'))
       await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await page.screenshot(path=str(OUT/f'{label}-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);assert not errors,errors;await page.screenshot(path=str(OUT/f'{label}-history.png'),full_page=True);record('Return-full-operator-React-loop-one-ticket-history',direction=direction,width=width,ACK_lost=width==390,audits=3)
      except Exception:
       await page.screenshot(path=str(OUT/f'{label}-failure.png'),full_page=True);(OUT/f'{label}-failure.html').write_text(await page.content());raise
      finally:await ctx.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import socket,uvicorn
 # Old Native #105 tabs, both directions, keep existing origin/document/key.
 for direction,width in[('RETUR_MASUK',390),('RETUR_KELUAR',1280)]:
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/('exact105-'+direction+'.log')).open('w')
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:A.auth(c);id=await create_return(c,direction)
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/return_second_ui_legacy.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno())},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='bcd6b4559575df46a5e6ef80cf169114afdfcdb0';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('Exact105 did not start')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await TR.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     await page.goto(origin+f'/timbangan/tiket/{id}');await ready(page,False);await fill_return(page,direction,'draft');key=await page.locator('[name=kunci]').input_value();doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();await ctx.set_offline(True);await page.locator('button[value=sementara]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert await counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{id}')as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;assert z.status==200 and P.ident(await E.saved_answer(key))==id and await page.evaluate('window.__fixtureDocument')==doc
     await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await ready(page);await fill_return(page,direction,'final');await save_return(page,origin,id,direction,'final');raw=await V.raw(id);assert len(raw['audits'])==3 and raw['ticket']['status_tiket']=='SELESAI';await page.screenshot(path=str(OUT/f'exact105-{direction}-cutover-detail.png'),full_page=True);record('exact105-old-Native-return-tab-queue-to-new-React-same-origin-document-key',direction=direction,width=width,audits=3)
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()
async def main():
 from app.timbangan import klien_produksi
 old=klien_produksi._minta;writes=[]
 async def boundary(*a,**kw):
  if a[0]!='GET':writes.append(a[0]);raise AssertionError('No PadiFlow write')
  assert not klien_produksi.terkonfigurasi();return await old(*a,**kw)
 klien_produksi._minta=boundary
 try:
  os.environ['TERAFLOW_REACT_RETUR_MASUK']='1';os.environ['TERAFLOW_REACT_RETUR_KELUAR']='1';os.environ[FLAG_UI]='1'
  await D.seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_return_incoming_v1')and rr._KEMAMPUAN.get('first_return_outgoing_v1')
  phase=os.getenv('SAVE_PHASE','api');assert phase in('api','linked','browser','recovery');await {'api':api,'linked':linked,'browser':browser,'recovery':recovery}[phase]();assert not writes
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:klien_produksi._minta=old;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
