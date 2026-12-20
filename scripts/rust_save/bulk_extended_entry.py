from bulk_writer_entry import *
import app.timbangan.service as SERVICE
from contextlib import asynccontextmanager
async def run(mode):
 results=[]
 def rec(case,**kw):results.append(dict(case=case,**kw));(OUT/f'extended-progress-{C}.json').write_text(json.dumps(results,indent=2))
 os.environ[curah.FLAG]='1'
 from hmu_core import Warehouse,PenempatanGudang
 async with Session()as db:
  db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang retur sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);ids=[]
  for customer in(1,1,2):
   p=await RI.payload(c,'stored','stored',supplier_id=str(customer),jumlah_karung='0',tara_lain_kg='0',tara_per_karung_kg='0',berat_acuan_kg='20');z=await RI.send(c,p);ids.append(P.ident(z.json()))
  tid=ids[0];file=ROOT/'tools'/f'bulk-ext-{C}.json';file.write_text(json.dumps(dict(ticket=tid,other=ids[1],wrong_customer=ids[2])))
  async def peer(op):
   p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bulk_audit_peer.py'),env={**os.environ,'BULK_AUDIT_FILE':str(file),'BULK_AUDIT_OPERATION':op},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
   data,_=await p.communicate();(OUT/('peer-'+op+'.log')).write_bytes(data);assert p.returncode==0,data.decode()[-2500:];return json.loads(file.read_text())
  async def form(id=tid):
   z=await c.get(f'/timbangan/tiket/{id}?mode=native');assert z.status_code==200
   import re
   found=re.search('name="retur_curah_proof" value="([a-f0-9]{64})"',z.text)
   p=await B.payload(c,id,aksi='selesai',berat_kg='14980',jumlah_karung='0',tara_per_karung_kg='0',berat_acuan_kg='20',waktu=X.STAMP)
   if found:p['retur_curah_proof']=found.group(1)
   return p
  async def edit(sql,args={}):
   async with Session()as db:await db.execute(text('SELECT pg_advisory_xact_lock(:key)'),{'key':curah.PF_BALANCE_LOCK});await db.execute(text(sql),args);await db.commit()
  try:
   data=await peer('prepare');rid=data['proposal'];p=await form();assert p.get('retur_curah_proof');raw=await V.raw(tid)
   if mode=='bulk-validation':
    os.environ[curah.FLAG]='0';z=await B.post(c,tid,p);assert z.status_code==422 and await V.raw(tid)==raw;os.environ[curah.FLAG]='1';rec('flag-off-holds-new-zero-bag-intent')
    q=await form(ids[1]);assert not q.get('retur_curah_proof');z=await B.post(c,ids[1],q);assert z.status_code==422;rec('unlinked-zero-bag-not-exempted')
    async with Session()as db:original=await db.scalar(text('SELECT muatan FROM retur_rincian WHERE id=:id'),{'id':rid})
    for name,sql,args,undo,uargs in[
      ('cancelled',"UPDATE retur_rincian SET status_pemeriksaan='dibatalkan'WHERE id=:id",{'id':rid},"UPDATE retur_rincian SET status_pemeriksaan='menunggu_timbang'WHERE id=:id",{'id':rid}),
      ('wrong-customer',"UPDATE outgoing_records SET pelanggan_id=2 WHERE id=910",{},"UPDATE outgoing_records SET pelanggan_id=1 WHERE id=910",{}),
      ('origin-not-finished',"UPDATE outgoing_records SET status='dimuat'WHERE id=910",{},"UPDATE outgoing_records SET status='selesai'WHERE id=910",{}),
      ('source-decreased',"UPDATE outgoing_items SET berat_kg=19 WHERE id=910",{},"UPDATE outgoing_items SET berat_kg=50 WHERE id=910",{})]:
     await edit(sql,args);z=await B.post(c,tid,p);assert z.status_code==422 and await V.raw(tid)==raw,(name,z.text);await edit(undo,uargs);rec('invalid-authority-rejected-before-write',case_variant=name)
    for name,change in [('fractional-containers',{'jumlah_karung':.5}),('non-curah-type',{'item_type':'pk_g2'}),('bad-mass',{'berat_kg':'NaN'}),('changed-version',{'berat_kg':'21'})]:
     rows=[{**original[0],**change}];await edit('UPDATE retur_rincian SET muatan=CAST(:j AS json)WHERE id=:id',{'id':rid,'j':json.dumps(rows)});z=await B.post(c,tid,p);assert z.status_code==422 and await V.raw(tid)==raw,(name,z.text)
     preview=await c.post(f'/timbangan/tiket/{tid}/pratinjau',data=p);assert preview.status_code==422,preview.text
     await edit('UPDATE retur_rincian SET muatan=CAST(:j AS json)WHERE id=:id',{'id':rid,'j':json.dumps(original)});rec('malformed-or-stale-proof-rejected',case_variant=name)
    # Existing positive-bag manual Native semantics stay available and separate.
    q=await B.payload(c,ids[1],aksi='selesai',berat_kg='14980',jumlah_karung='1',tara_per_karung_kg='0',berat_acuan_kg='20',waktu=X.STAMP);z=await RI.send(c,q,ids[1],native=True);assert(await V.raw(ids[1]))['ticket']['status_tiket']=='SELESAI';rec('normal-positive-container-Native-final-unchanged')
    await edit('UPDATE retur_rincian SET wajib_manual=true WHERE id=:id',{'id':rid});p=await form();z=await B.post(c,tid,p);assert z.status_code==200,z.text;data=await peer('manual-held');assert data['manual_held'];rec('manual-verification-not-bypassed-no-PF-receipt-or-stock')
   elif mode=='bulk-race':
    # PF source wins the balance lock: TF rechecks after waiting, no stale save.
    reached=asyncio.Event()
    def observe(conn,cursor,statement,parameters,context,executemany):
     if 'pg_advisory_xact_lock'in statement:reached.set()
    async with Session()as db:
     await db.execute(text('SELECT pg_advisory_xact_lock(:key)'),{'key':curah.PF_BALANCE_LOCK});event.listen(B.engine.sync_engine,'before_cursor_execute',observe)
     try:
      task=asyncio.create_task(B.post(c,tid,p));await asyncio.wait_for(reached.wait(),10);await db.execute(text("UPDATE retur_rincian SET status_pemeriksaan='dibatalkan'WHERE id=:id"),{'id':rid});await db.commit();z=await asyncio.wait_for(task,15)
     finally:event.remove(B.engine.sync_engine,'before_cursor_execute',observe)
    assert z.status_code==422 and await V.raw(tid)==raw;rec('source-cancel-wins-lock-stale-write-held-no-deadlock')
    await edit("UPDATE retur_rincian SET status_pemeriksaan='menunggu_timbang'WHERE id=:id",{'id':rid});p=await form()
    # TF wins compatible lock order; PF188 receiving waits for local commit.
    held=asyncio.Event();release=asyncio.Event();original=SERVICE.ambil_kode_terkunci
    async def pause(db,kode):
     t=await original(db,kode)
     if t and t.id==tid and t.status_tiket=='TERBUKA':held.set();await asyncio.wait_for(release.wait(),20)
     return t
    class Lost(httpx.AsyncBaseTransport):
     async def handle_async_request(self,request):
      response=await httpx.ASGITransport(app=B.app).handle_async_request(request);await response.aread();assert response.status_code==200;raise httpx.ReadTimeout('synthetic committed response lost')
    async with httpx.AsyncClient(transport=Lost(),base_url='http://fixture',cookies=c.cookies,trust_env=False)as lossy:
     SERVICE.ambil_kode_terkunci=pause
     task=asyncio.create_task(B.post(lossy,tid,p));await asyncio.wait_for(held.wait(),15);receiver=asyncio.create_task(peer('accept'))
     try:
      waiting=False
      for _ in range(200):
       async with Session()as db:waiting=bool(await db.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE datname=current_database() AND wait_event_type='Lock' AND query LIKE '%pg_advisory_xact_lock%')")))
       if waiting:break
       await asyncio.sleep(.025)
      assert waiting,'PF receiver never waited on shared lock';release.set()
      try:await asyncio.wait_for(task,15)
      except httpx.ReadTimeout:pass
      else:raise AssertionError('expected lost ACK')
      data=await asyncio.wait_for(receiver,15)
     finally:release.set();SERVICE.ambil_kode_terkunci=original
    final=await V.raw(tid);before=await all_state();z=await B.post(c,tid,p);assert z.status_code==200 and await V.raw(tid)==final and await all_state()==before and len(final['audits'])==2;rec('TF-commit-PF188-receive-lock-order-ACK-lost-one-ticket-receipt-stock',**data['accepted'])
    await peer('retry');assert await all_state()==before;rec('post-timeout-PF-retry-no-table-mutation')
   elif mode=='bulk-browser':
    os.environ['TERAFLOW_REACT_OPERATOR']='1'
    from playwright.async_api import async_playwright,expect
    async with Session()as db:code=(await db.get(T,tid)).kode
    async with S.peer()as pf:
     old=KP.settings;KP.settings=replace(old,produksi_api_url=pf,produksi_api_token='synthetic-only',produksi_web_url=pf)
     try:
      async with A.fixture_server()as origin:
       async with async_playwright()as pw:
        browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);width=390 if C==41 else 1280
        try:
         ctx=await TR.context(browser,origin,width);page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
         await page.goto(origin+'/timbangan/tiket?tab=truk');await page.locator('[name=q]').first.fill(code);await page.get_by_role('button',name='Cari',exact=True).click();link=page.locator(f'a[href="/timbangan/tiket/{tid}"],a[href^="/timbangan/tiket/{tid}?"]');await expect(link).to_have_count(1);await link.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();assert await page.locator('[name=retur_curah_proof]').input_value();await expect(page.get_by_text('Retur curah sesuai pengajuan PadiFlow memakai kg. Jumlah karung tidak diperlukan.',exact=True)).to_be_visible();await page.locator('[name=berat_kg]').fill('14980')
         await expect(page.locator('[data-fw-hasil]')).to_contain_text('Netto timbangan');await page.screenshot(path=str(OUT/f'bulk-preview-{width}.png'),full_page=True)
         async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+f'/timbangan/tiket/{tid}')as pending:await page.locator('button[value=selesai]').click()
         response=await pending.value;assert response.status==200;await page.wait_for_url('**/timbangan/transaksi/'+str(tid)+'?ok=*');await expect(page.locator('[data-detail-retur]')).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible();data=await peer('accept');await page.screenshot(path=str(OUT/f'bulk-detail-{width}.png'),full_page=True);assert not errors,errors
         async with Session()as db:assert await db.scalar(text('SELECT count(*)FROM timbangan_transaksi WHERE kode=:code'),{'code':code})==1
         rec('operator-active-ticket-preview-final-detail-PF188-receipt',width=width,**data['accepted'])
         await page.goto(origin+'/timbangan/transaksi');await page.locator('[name=cari]').fill(code);await page.get_by_role('button',name='Cari',exact=True).click();await expect(page.locator('.rh-table tbody tr')).to_have_count(1);await expect(page.locator('.rh-table')).to_contain_text(code);await expect(page.locator('#pembuka')).not_to_be_visible();await page.screenshot(path=str(OUT/f'bulk-history-{width}.png'),full_page=True);rec('history-one-canonical-row-after-final-and-PF-retry',width=width);await ctx.close()
        finally:await browser.close()
     finally:KP.settings=old
  finally:file.unlink(missing_ok=True)
 return results
