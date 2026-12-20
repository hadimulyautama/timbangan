"""Supplier return read workflow: exact112 Native context, PF188 HTTP, owned PG."""
from supplier_effective_entry import *
import supplier_effective_entry as S
from app.timbangan.detail.persistence import supplier_return as SR,linked_rust as LR,dao
from app.timbangan.detail.presentation import supplier_return as HTTP
from app.timbangan.models import TimbanganCetak,TimbanganPemeriksaan
from sqlalchemy import event
import types,subprocess,statistics,time
from starlette.responses import HTMLResponse
from decimal import Decimal
async def browser_cases(tid,rec):
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin_tf:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width in(390,1280):
     ctx=await TR.context(browser,origin_tf,width);page=await ctx.new_page();writes=[];errors=[];api=[];page.on('request',lambda q:writes.append(q.url)if q.method!='GET'else api.append(q.url)if'/api/'in q.url else None);page.on('pageerror',lambda x:errors.append(str(x)))
     try:
      before=await all_state();await page.goto(origin_tf+'/timbangan/transaksi');await page.locator(f'[data-riwayat-id="{tid}"] a[href*="/transaksi/{tid}?"]').first.click()
      await expect(page.locator(f'[data-detail-supplier-return="{tid}"]')).to_be_visible();await expect(page.get_by_role('region',name='Pencatatan efektif PadiFlow')).to_be_visible()
      await expect(page.get_by_role('region',name='Hasil timbang retur pemasok')).to_contain_text('50,00 kg');await expect(page.get_by_role('region',name='Pencatatan efektif PadiFlow')).to_contain_text('20,00 kg')
      await page.get_by_role('button',name='Perbarui status baca',exact=True).click();await expect(page.get_by_role('button',name='Perbarui status baca',exact=True)).to_be_enabled()
      await page.get_by_text('Jejak & dokumen',exact=True).click();await expect(page.get_by_role('heading',name='Riwayat cetak')).to_be_visible();assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
      await page.screenshot(path=str(OUT/f'supplier-detail-{width}.png'),full_page=True)
      assert not writes and not errors and await all_state()==before,(writes,errors)
      assert not any('/api/v3/detail?'in u or'/api/v1/detail-pengiriman?'in u for u in api),api
      # A new tab with an older backend lacking this route keeps its Native detail.
      await page.route('**/api/v1/detail-retur-supplier?*',lambda route:route.fulfill(status=404,content_type='application/json',body='{"detail":"Not Found"}'))
      await page.reload();await page.wait_for_url('**mode=native**');await expect(page.locator('[data-retur-supplier]')).to_be_visible()
      rec('History-detail-refresh-prints-old-backend-Native-HP-desktop-GET-only',width=width)
     finally:await ctx.close()
   finally:await browser.close()

async def run():
 results=[]
 def rec(case,**kw):
  results.append(dict(case=case,**kw));(OUT/f'supplier-detail-{C}.json').write_text(json.dumps(results,indent=2))
 os.environ['TERAFLOW_REACT_SUPPLIER_RETURN_DETAIL']='1'
 os.environ['TERAFLOW_RUST_SUPPLIER_RETURN_DETAIL']='1'
 try:code=subprocess.check_output(['git','show','ff905c85636dedb4aff98b336cd4a48bc81cdf4f:app/timbangan/routes/transaksi.py'],text=True,stderr=subprocess.DEVNULL)
 except subprocess.CalledProcessError:code=(ROOT/'tools/oracle112/transaksi.py').read_text()
 import hashlib
 assert hashlib.sha256(code.encode()).hexdigest()=='f12ac9ac95d177ccb6a116c396767773731b5608fb06088e8703ed566df5d6e0'
 oracle=types.ModuleType('exact112_native_transaksi');oracle.__package__='app.timbangan.routes';exec(compile(code,'exact112_native_transaksi.py','exec'),oracle.__dict__)
 async def native_view(tid,akun):
  captured={}
  def render(request,template,**kw):captured.update(kw);return HTMLResponse('fixture only')
  oracle.render=render
  from starlette.requests import Request
  req=Request(dict(type='http',method='GET',path=f'/timbangan/transaksi/{tid}',query_string=b'mode=native',headers=[],scheme='http',server=('fixture',80)))
  async with Session()as db:await oracle.rincian(tid,req,akun,db)
  return captured
 async def account(aid=11):
  from linked_readers_probe import actor
  return await actor(aid)
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);tid,rid=await S.seed_supplier(c)
  p=await RO.payload(c,'stored','stored');z=await RO.send(c,p);open_id=P.ident(z.json())
  async with Session()as db:
   for i,who in enumerate([101,102,None],1):db.add(TimbanganCetak(transaksi_id=tid,urutan=i,format='80MM'if i==1 else'NCR',ulang=i>1,revisi=i-1,oleh_id=who,alasan=None if i==1 else'Cetak ulang sintetis'))
   await db.commit()
  async with S.peer()as origin:
   old=KP.settings;KP.settings=replace(old,produksi_api_url=origin,produksi_api_token='synthetic-only',produksi_web_url=origin)
   old_settings=SR.settings;SR.settings=replace(SR.settings,produksi_web_url=origin)
   try:
    assert LR.available('supplier_return')
    if os.getenv('UJI_SUPPLIER_BROWSER_ONLY')=='1':
     if C==41:await browser_cases(tid,rec)
     return results
    async def parity(tid,aid=11):
     a=await account(aid);before=await all_state();expected=await native_view(tid,a)
     result=await SR.read(tid,a);reader=result.pop('_reader','native-readonly');assert reader=='laravel-rust',reader
     t=result['ticket'];native=expected['b'].trx
     assert t['id']==native.id and t['kode']==native.kode and t['pihak']==expected['b'].pihak_tampil
     assert t['supplier_return']['source']==SR.safe(expected['retur_supplier']),(t['supplier_return']['source'],SR.safe(expected['retur_supplier']))
     for k in dao.WEIGHTS:
      v=getattr(native,k);assert(t[k]is None)if v is None else Decimal(t[k])==Decimal(str(v)),(k,t[k],v)
     assert t['cetak']==dao.serialize(native,expected['b'].pihak_tampil,expected['cetak'])['cetak']
     assert await all_state()==before
     return result
    for who in(11,12):
     data=await parity(tid,who);p=data['ticket']['supplier_return']['source']['pengajuan']
     assert Decimal(p['efektif']['total_kg'])==20 and Decimal(p['penyelesaian']['total_kg'])==50 and Decimal(data['ticket']['berat_barang_kg'])==50
     rec('exact112-Native-template-and-PF188-parity-physical50-initial50-effective20',actor=who)
    await parity(open_id);rec('unlinked-open-no-second-weight-no-invented-zero')
    a=await account();before=await all_state();old_native=SR.native_local;queries=[]
    async def never(*a,**kw):raise AssertionError('Native business fallback')
    def spy(conn,cursor,q,params,ctx,many):queries.append(q)
    SR.native_local=never;event.listen(B.engine.sync_engine,'before_cursor_execute',spy)
    try:
     reads=await asyncio.gather(*(SR.read(tid,a)for _ in range(3)));assert all(r['_reader']=='laravel-rust'and r==reads[0]for r in reads)
     assert not any(any(n in q.lower()for n in('timbangan_transaksi','timbangan_cetak','timbangan_muatan','timbangan_jenis'))for q in queries)
    finally:SR.native_local=old_native;event.remove(B.engine.sync_engine,'before_cursor_execute',spy)
    assert await all_state()==before;rec('parallel-GET-one-snapshot-no-Native-business-read-155-tables-invariant',tables=len(before))
    timings={'native':[],'rust':[]}
    for _ in range(7):
     start=time.perf_counter();local=await SR.native_local(tid);timings['native'].append((time.perf_counter()-start)*1000)
     start=time.perf_counter();raw=await LR.read('supplier_return',tid,a);timings['rust'].append((time.perf_counter()-start)*1000)
     raw.pop('_reader');assert raw==local
    med={k:statistics.median(v)for k,v in timings.items()};assert med['rust']<=max(med['native']*1.3,med['native']+10),med
    rec('local-reader-performance-no-significant-regression',median_ms=med,samples_ms=timings)
    binary=os.environ['TERAFLOW_RUST_BIN'];await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/reader112');await rr.mulai();calls=[];stream=rr._KLIEN.stream
    def dispatched(*args,**kw):calls.append(args);return stream(*args,**kw)
    rr._KLIEN.stream=dispatched
    try:
     z=await SR.read(tid,a);assert z.pop('_reader','native-readonly')=='native-readonly'and z['state']=='detail'and not calls and await all_state()==before
    finally:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
    rec('old112-capability-fallback-before-RPC-same-ticket')
    # Route-level API uses real session and Native post-delivery gate.
    url='/timbangan/api/v1/detail-retur-supplier?id='+str(tid)
    z=await c.get(url);assert z.status_code==200 and z.headers['x-teraflow-detail-reader']=='laravel-rust',z.text
    assert Decimal(z.json()['ticket']['supplier_return']['source']['pengajuan']['efektif']['total_kg'])==20
    assert(await c.get(url,headers={'x-teraflow-scope':'different'})).status_code==409
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as anon:assert(await anon.get(url)).status_code in(303,401,403)
    rec('operator-HTTP-scope-session-cache-private-no-store')
    for cancelled,where in[(True,'di_luar'),(True,'kembali'),(False,None)]:
     async with Session()as db:await db.execute(text('UPDATE retur_supplier_efektif SET dibatalkan=:v,keberadaan=:k WHERE retur_supplier_id=:r'),dict(v=cancelled,k=where,r=rid));await db.commit()
     got=await parity(tid);ef=got['ticket']['supplier_return']['source']['pengajuan']['efektif'];assert ef['dibatalkan_administratif']==cancelled and ef['keberadaan']==where
     rec('effective-recording-state-not-physical-or-stock-receipt',cancelled=cancelled,where=where)
    original=KP.detail_retur_supplier
    async def legacy(*args,**kw):
     d=await original(*args,**kw);d.pop('pencatatan_efektif',None);return d
    KP.detail_retur_supplier=legacy
    try:got=await parity(tid);assert'efektif'not in got['ticket']['supplier_return']['source']['pengajuan']
    finally:KP.detail_retur_supplier=original
    rec('old-provider-without-optional-effective-keeps-initial-history')
    for fault in('denied','outage','wrong-supplier'):
     async def broken(*args,fault=fault,**kw):
      if fault=='denied':raise KP.ProduksiDilarang('synthetic denied')
      if fault=='outage':raise KP.ProduksiTakTersedia('synthetic timeout')
      d=await original(*args,**kw);d['supplier_id']=2147483647;return d
     KP.detail_retur_supplier=broken
     try:
      before=await all_state();z=await c.get(url);assert z.status_code==200
      t=z.json()['ticket'];assert t['supplier_return']['source']['status']==('dibatasi'if fault=='denied'else'tidak_pasti')and t['supplier_return']['source']['pengajuan']is None and Decimal(t['berat_barang_kg'])==50 and await all_state()==before
     finally:KP.detail_retur_supplier=original
     rec('source-fault-preserves-physical-no-success-or-zero',fault=fault)
    for flag in('0','1'):
     os.environ['TERAFLOW_RUST_SUPPLIER_RETURN_DETAIL']=flag;z=await c.get(url);assert z.status_code==200 and z.headers['x-teraflow-detail-reader']==('laravel-rust'if flag=='1'else'native-readonly')
    rec('Rust-flag-off-Native-projection-identical-contract')
    os.environ['TERAFLOW_REACT_SUPPLIER_RETURN_DETAIL']='0'
    try:assert(await c.get(url)).json()['state']=='native';z=await c.get(f'/timbangan/transaksi/{tid}');assert'meta name="teraflow-supplier-return"'not in z.text
    finally:os.environ['TERAFLOW_REACT_SUPPLIER_RETURN_DETAIL']='1'
    rec('UI-flag-off-whole-Native-fallback')
    from starlette.responses import Response
    from app.timbangan.main import health
    h=Response();await health(h);assert h.headers['x-teraflow-supplier-return-detail']=='react-rust-ready'
    # Actual company and PadiFlow grants are enforced by existing sessions/provider.
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as other:
     claims={'b':1,'company_id':83-C,'ruang_id':f'00000000-0000-4000-8000-{83-C:012}'}
     token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra=claims);other.cookies.set(B.security.NAMA_COOKIE,token)
     denied=await other.get(url);assert denied.status_code in(303,401,403)and'supplier_return'not in denied.text
    rec('wrong-company-session-rejected-before-payload')
    async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='padiflow'"),{'c':C});await db.commit()
    try:
     z=await c.get(url);assert z.status_code==200 and z.json()['ticket']['supplier_return']['source']['status']=='dibatasi'and z.json()['ticket']['supplier_return']['source_href']is None
    finally:
     async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='padiflow'"),{'c':C});await db.commit()
    rec('real-PF-product-revocation-keeps-local-result-no-source-details')
    # Source guards keep a full original page for unreviewed rules.
    hashes=SR._SOURCE_HASHES;SR._SOURCE_HASHES={**hashes,'app/timbangan/rincian_supplier.py':'0'*64};SR.source_ok.cache_clear()
    try:assert(await c.get(url)).json()['state']=='native'
    finally:SR._SOURCE_HASHES=hashes;SR.source_ok.cache_clear()
    rec('source-pin-mismatch-falls-back-whole-Native-page')
    async with Session()as db:p=TimbanganPemeriksaan(transaksi_id=tid);db.add(p);await db.flush();pid=p.id;await db.commit()
    try:
     before=await all_state();assert(await c.get(url)).json()['state']=='native'and await all_state()==before
    finally:
     async with Session()as db:await db.delete(await db.get(TimbanganPemeriksaan,pid));await db.commit()
    rec('inspection-keeps-original-Native-page')
    for value in('0','-1','2147483648','not-an-id'):
     bad=await c.get('/timbangan/api/v1/detail-retur-supplier',params={'id':value});assert bad.status_code==422
    rec('invalid-IDs-rejected-without-data')
    original_read=SR.read
    async def race(*args,**kw):
     result=await original_read(*args,**kw)
     async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET peran='admin'WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
     return result
    SR.read=race
    try:
     z=await c.get(url);assert z.status_code==409 and z.json()['code']=='SESSION_CHANGED'and'ticket'not in z.json()
    finally:
     SR.read=original_read
     async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET peran='operator'WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
    await account()
    rec('post-read-role-change-denied-before-delivery')
    if C==41 and os.getenv('UJI_SUPPLIER_API_ONLY')!='1':await browser_cases(tid,rec)
   finally:KP.settings=old;SR.settings=old_settings
 return results
