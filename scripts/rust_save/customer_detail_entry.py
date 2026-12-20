"""Owned PG customer return read delta; Native113 oracle and unchanged PF188."""
from supplier_effective_entry import *
import supplier_effective_entry as S
import return_incoming_entry as RI
from app.timbangan.detail.persistence import customer_return as CR,linked_rust as LR,dao
from app.timbangan import rincian_retur as source
from app.timbangan.models import TimbanganCetak,TimbanganPemeriksaan
from app.timbangan.retur_masuk import curah
from sqlalchemy import event,select
from decimal import Decimal
import types,subprocess,hashlib,time,statistics

async def browser_cases(tid,rec):
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as tf:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width,actor_id in[(w,a)for w in(390,1280)for a in(11,12)]:
     ctx=await TR.context(browser,tf,width);await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(actor_id,versi=1),url=tf)]);page=await ctx.new_page();writes=[];errors=[];calls=[]
     page.on('request',lambda q:writes.append(q.url)if q.method!='GET'else calls.append(q.url)if'/api/'in q.url else None);page.on('pageerror',lambda x:errors.append(str(x)))
     try:
      before=await all_state();await page.goto(tf+'/timbangan/transaksi');await page.locator(f'[data-riwayat-id="{tid}"] a[href*="/transaksi/{tid}?"]').first.click()
      await expect(page.locator(f'[data-detail-customer-return="{tid}"]')).to_be_visible();await expect(page.get_by_role('region',name='Hasil timbang retur pelanggan')).to_contain_text('20,00 kg')
      if actor_id==12:
       await expect(page.get_by_role('region',name='Catatan penerimaan retur')).to_contain_text('20,00 kg');await expect(page.get_by_text('Curah · tanpa karung',exact=True)).to_be_visible()
      else:
       await expect(page.locator('[data-customer-return-status="dibatasi"]')).to_be_visible();await expect(page.get_by_role('region',name='Catatan penerimaan retur')).to_have_count(0)
      await page.get_by_role('button',name='Perbarui status baca',exact=True).click();await expect(page.get_by_role('button',name='Perbarui status baca',exact=True)).to_be_enabled()
      await page.get_by_text('Jejak & dokumen',exact=True).click();await expect(page.get_by_role('heading',name='Riwayat cetak')).to_be_visible();assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
      await page.screenshot(path=str(OUT/f'customer-detail-{actor_id}-{width}.png'),full_page=True);assert not writes and not errors and await all_state()==before,(writes,errors)
      assert not any('/api/v3/detail?'in u or'/api/v1/detail-pengiriman?'in u for u in calls),calls
      await page.route('**/api/v1/detail-retur-pelanggan?*',lambda route:route.fulfill(status=404,content_type='application/json',body='{"detail":"Not Found"}'))
      await page.reload();await page.wait_for_url('**mode=native**');await expect(page.locator('[data-detail-retur]')).to_be_visible()
      rec('History-detail-refresh-origin-receipt-prints-old-backend-Native-GET-only',width=width,actor=actor_id)
     finally:await ctx.close()
   finally:await browser.close()

async def run():
 results=[]
 def rec(case,**kw):results.append(dict(case=case,**kw));(OUT/f'customer-detail-{C}.json').write_text(json.dumps(results,indent=2))
 try:code=subprocess.check_output(['git','show','b86b6675937ac77369a832357f62c316573ddf1b:app/timbangan/rincian_retur.py'],text=True,stderr=subprocess.DEVNULL)
 except subprocess.CalledProcessError:code=(ROOT/'tools/oracle113/rincian_retur.py').read_text()
 assert hashlib.sha256(code.encode()).hexdigest()=='9f16430a9cb9baefc75248b6e81b52362c6f8929a15b2b5440fd58d72e6e1a9c'
 oracle=types.ModuleType('exact113_rincian_retur');oracle.__package__='app.timbangan';exec(compile(code,'exact113_rincian_retur.py','exec'),oracle.__dict__)
 async def account(aid=11):
  from linked_readers_probe import actor
  return await actor(aid)
 from hmu_core import Warehouse,PenempatanGudang
 async with Session()as db:
  db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang retur sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
 os.environ[curah.FLAG]='1'
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);ids=[]
  for customer in(1,1,2):
   p=await RI.payload(c,'stored','stored',supplier_id=str(customer),jumlah_karung='0',tara_lain_kg='0',tara_per_karung_kg='0',berat_acuan_kg='20');z=await RI.send(c,p);ids.append(P.ident(z.json()))
  tid=ids[0];file=ROOT/'tools'/f'customer-detail-{C}.json';file.write_text(json.dumps(dict(ticket=tid,other=ids[1],wrong_customer=ids[2])))
  async def operation(op):
   child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bulk_audit_peer.py'),env={**os.environ,'BULK_AUDIT_FILE':str(file),'BULK_AUDIT_OPERATION':op},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
   data,_=await child.communicate();(OUT/f'peer-{op}.log').write_bytes(data);assert child.returncode==0,data.decode()[-2500:];return json.loads(file.read_text())
  async def parity(tid,aid=12):
   a=await account(aid);before=await all_state()
   async with Session()as db:
    b=await B.service.ambil_transaksi(db,tid);t=b.trx;prints=list(await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id==tid).order_by(TimbanganCetak.urutan)))
    old=await oracle.baca(db,t,a,None,prints);new=await source.baca(db,t,a,None,prints);assert CR.safe(old)==CR.safe(new)
    weights={k:getattr(t,k)for k in dao.WEIGHTS};cargo=dao.serialize(t,b.pihak_tampil,prints);expected=CR.project(old)
   got=await CR.read(tid,a);reader=got.pop('_reader','native-readonly');assert reader=='laravel-rust',reader
   ticket=got['ticket'];assert ticket['customer_return']['source']==expected,(ticket['customer_return']['source'],expected)
   for k,v in weights.items():assert(ticket[k]is None)if v is None else Decimal(ticket[k])==Decimal(str(v)),(k,ticket[k],v)
   for k in('muatan','langkah','cetak'):assert ticket[k]==cargo[k]
   assert await all_state()==before
   return got
  await operation('prepare')
  async with S.peer()as origin:
   old=KP.settings;KP.settings=replace(old,produksi_api_url=origin,produksi_api_token='synthetic-only',produksi_web_url=origin);old_CR=CR.settings;CR.settings=replace(CR.settings,produksi_web_url=origin)
   try:
    assert LR.available('customer_return')
    z=await parity(tid);v=z['ticket'];rec('linked-open-Native113-parity-no-second-weight-no-receipt',source_status=v['customer_return']['source']['status'],second=v['timbang2_kg']);assert v['status_tiket']=='TERBUKA'and v['timbang2_kg']is None and v['customer_return']['source']['data']['penerimaan']is None,(v['status_tiket'],v['timbang2_kg'],v['customer_return']['source'])
    z=await parity(ids[1]);assert z['ticket']['customer_return']['source']['status']=='belum';rec('unlinked-no-name-or-weight-guess')
    # Existing Native writer finalizes only owned synthetic data; API under test never writes.
    html=await c.get(f'/timbangan/tiket/{tid}?mode=native')
    import re
    proof=re.search('name="retur_curah_proof" value="([a-f0-9]{64})"',html.text);assert proof
    p=await B.payload(c,tid,aksi='selesai',berat_kg='14980',jumlah_karung='0',tara_per_karung_kg='0',berat_acuan_kg='20',waktu=X.STAMP);p['retur_curah_proof']=proof.group(1)
    final=await B.post(c,tid,p);assert final.status_code==200,final.text
    accepted=await operation('accept');assert accepted['accepted']['receipt_count']==1
    before=await all_state();await operation('retry');assert await all_state()==before
    rec('existing-Native-final20-of50-PF188-one-receipt-stock20-original50-retry',**accepted['accepted'])
    async with Session()as db:
     for i,who in enumerate([101,102,None],1):db.add(TimbanganCetak(transaksi_id=tid,urutan=i,format='80MM'if i==1 else'NCR',ulang=i>1,revisi=i-1,oleh_id=who,alasan=None if i==1 else'Cetak ulang sintetis'))
     await db.commit()
    for aid in(11,12):
     z=await parity(tid,aid);v=z['ticket']['customer_return']['source'];assert Decimal(z['ticket']['total_tara_kg'])==0
     if aid==11:assert v['status']=='dibatasi'and v['data']is None
     else:assert v['status']=='diterima_otomatis'and Decimal(v['data']['penerimaan']['berat_stok_kg'])==20 and v['data']['muatan'][0]['jumlah_karung']==0
     rec('closed-Native113-role-policy-parity-operator-local-admin-source',actor=aid,status=v['status'])
    c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1))
    if os.getenv('UJI_CUSTOMER_BROWSER_ONLY')=='1':
     if C==41:await browser_cases(tid,rec)
     return results
    a=await account(12);before=await all_state();old_native=CR.native_local;queries=[]
    async def never(*a,**kw):raise AssertionError('Native business fallback')
    def spy(conn,cursor,q,params,ctx,many):queries.append(q)
    CR.native_local=never;event.listen(B.engine.sync_engine,'before_cursor_execute',spy)
    try:
     reads=await asyncio.gather(*(CR.read(tid,a)for _ in range(3)));assert all(r['_reader']=='laravel-rust'and r==reads[0]for r in reads)
     assert not any(any(n in q.lower()for n in('timbangan_transaksi','timbangan_cetak','timbangan_muatan','timbangan_jenis'))for q in queries),queries
    finally:CR.native_local=old_native;event.remove(B.engine.sync_engine,'before_cursor_execute',spy)
    assert await all_state()==before;rec('parallel-GET-no-Native-business-shadow-155-tables-invariant',tables=len(before))
    timings={'native':[],'rust':[]}
    for _ in range(7):
     start=time.perf_counter();expect=await CR.native_local(tid);timings['native'].append((time.perf_counter()-start)*1000)
     start=time.perf_counter();raw=await LR.read('customer_return',tid,a);timings['rust'].append((time.perf_counter()-start)*1000);raw.pop('_reader');assert raw==expect
    med={k:statistics.median(v)for k,v in timings.items()};assert med['rust']<=max(med['native']*1.3,med['native']+10),med;rec('local-performance-no-significant-regression',median_ms=med,samples_ms=timings)
    binary=os.environ['TERAFLOW_RUST_BIN'];await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/reader113');await rr.mulai();calls=[];stream=rr._KLIEN.stream
    def dispatched(*args,**kw):calls.append(args);return stream(*args,**kw)
    rr._KLIEN.stream=dispatched
    try:z=await CR.read(tid,a);assert z.pop('_reader','native-readonly')=='native-readonly'and not calls and z['state']=='detail'
    finally:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
    rec('old113-no-new-capability-fallback-before-RPC')
    url='/timbangan/api/v1/detail-retur-pelanggan?id='+str(tid)
    z=await c.get(url);assert z.status_code==200 and z.headers['x-teraflow-detail-reader']=='laravel-rust',z.text
    assert(await c.get(url,headers={'x-teraflow-scope':'wrong'})).status_code==409
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as anon:assert(await anon.get(url)).status_code in(303,401,403)
    rec('HTTP-operator-session-scope-and-private-no-store')
    for field,value in [('status_transaksi','VOID'),('status_tiket','DITUTUP_PAKSA')]:
     async with Session()as db:t=await db.get(T,tid);saved=getattr(t,field);setattr(t,field,value);await db.commit()
     try:
      got=await parity(tid);assert got['ticket'][field]==value
     finally:
      async with Session()as db:t=await db.get(T,tid);setattr(t,field,saved);await db.commit()
     rec('historical-Native113-parity-preserves-physical-and-receipt',field=field)
    async with Session()as db:t=await db.get(T,tid);saved_customer=t.pelanggan_id;t.pelanggan_id=2;await db.commit()
    try:
     before=await all_state();z=await c.get(url);assert z.status_code==200 and z.json()['ticket']['customer_return']['source']['status']=='tidak_pasti'and z.json()['ticket']['customer_return']['source']['data']is None and await all_state()==before
    finally:
     async with Session()as db:t=await db.get(T,tid);t.pelanggan_id=saved_customer;await db.commit()
    rec('real-linked-customer-mismatch-does-not-disclose-source')
    original=KP.detail_retur
    for fault in('denied','outage','wrong-customer'):
     async def broken(*args,fault=fault,**kw):
      if fault=='denied':raise KP.ProduksiDilarang('synthetic denied')
      if fault=='outage':raise KP.ProduksiTakTersedia('synthetic timeout')
      d=await original(*args,**kw);d['pelanggan_id']=2147483647;return d
     KP.detail_retur=broken
     try:
      before=await all_state();z=await c.get(url);v=z.json()['ticket'];assert z.status_code==200 and v['customer_return']['source']['status']==('dibatasi'if fault=='denied'else'tidak_pasti')and v['customer_return']['source']['data']is None and Decimal(v['berat_barang_kg'])==20 and await all_state()==before
     finally:KP.detail_retur=original
     rec('source-fault-retains-physical-not-zero-or-success',fault=fault)
    # Operational projection filters unknown source fields without guessing identity or units.
    async def extra(*args,**kw):
     d=await original(*args,**kw);d['harga_rahasia']='synthetic-private';d['muatan'][0]['harga_rahasia']='synthetic-private';return d
    KP.detail_retur=extra
    try:z=await c.get(url);assert'harga_rahasia'not in z.text
    finally:KP.detail_retur=original
    rec('unknown-financial-fields-not-forwarded')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as other:
     claims={'b':1,'company_id':83-C,'ruang_id':f'00000000-0000-4000-8000-{83-C:012}'};token=B.security._token.buat_token(B.security._kunci(),akun_id=12,versi=1,umur_detik=60,ekstra=claims);other.cookies.set(B.security.NAMA_COOKIE,token);z=await other.get(url);assert z.status_code in(303,401,403)and'customer_return'not in z.text
    rec('wrong-company-session-rejected')
    async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=2 AND produk='padiflow'"),{'c':C});await db.commit()
    try:z=await c.get(url);assert z.status_code==200 and z.json()['ticket']['customer_return']['source']['status']=='dibatasi'
    finally:
     async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=2 AND produk='padiflow'"),{'c':C});await db.commit()
    rec('real-PF-product-revocation-no-source-payload')
    hashes=CR._SOURCE_HASHES;CR._SOURCE_HASHES={**hashes,'app/timbangan/rincian_retur.py':'0'*64};CR.source_ok.cache_clear()
    try:assert(await c.get(url)).json()['state']=='native'
    finally:CR._SOURCE_HASHES=hashes;CR.source_ok.cache_clear()
    rec('source-guard-whole-Native-fallback')
    for flag in('0','1'):
     os.environ['TERAFLOW_RUST_CUSTOMER_RETURN_DETAIL']=flag;z=await c.get(url);assert z.status_code==200 and z.headers['x-teraflow-detail-reader']==('laravel-rust'if flag=='1'else'native-readonly')
    rec('Rust-flag-off-native-contract-kept')
    os.environ['TERAFLOW_REACT_CUSTOMER_RETURN_DETAIL']='0'
    try:assert(await c.get(url)).json()['state']=='native';assert'teraflow-customer-return'not in(await c.get(f'/timbangan/transaksi/{tid}')).text
    finally:os.environ['TERAFLOW_REACT_CUSTOMER_RETURN_DETAIL']='1'
    rec('UI-flag-off-Native-whole-page')
    async with Session()as db:p=TimbanganPemeriksaan(transaksi_id=tid);db.add(p);await db.flush();pid=p.id;await db.commit()
    try:before=await all_state();assert(await c.get(url)).json()['state']=='native'and await all_state()==before
    finally:
     async with Session()as db:await db.delete(await db.get(TimbanganPemeriksaan,pid));await db.commit()
    rec('inspection-keeps-whole-Native')
    original_read=CR.read
    async def race(*args,**kw):
     result=await original_read(*args,**kw)
     async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET peran='operator'WHERE company_id=:c AND user_id=2 AND produk='teraflow'"),{'c':C});await db.commit()
     return result
    CR.read=race
    try:z=await c.get(url);assert z.status_code==409 and'ticket'not in z.json()
    finally:
     CR.read=original_read
     async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET peran='admin'WHERE company_id=:c AND user_id=2 AND produk='teraflow'"),{'c':C});await db.commit()
    await account(12);rec('post-read-role-race-denies-delivery')
    if C==41 and os.getenv('UJI_CUSTOMER_API_ONLY')!='1':await browser_cases(tid,rec)
   finally:KP.settings=old;CR.settings=old_CR;file.unlink(missing_ok=True)
 return results
