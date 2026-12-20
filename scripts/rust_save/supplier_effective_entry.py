"""Consumer-only optional PF effective recording; exact live source, owned PG fixtures."""
from transfer_second_ui_entry import *
import return_outgoing_entry as RO
from dataclasses import replace
from contextlib import asynccontextmanager
from app.timbangan import klien_produksi as KP,rincian_supplier as RS
results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,production=False),indent=2))
async def setup():
 await D.seed()
 from hmu_core import ProdukAplikasiPerusahaan,AksesProdukAnggota,IntegrasiProdukPerusahaan
 async with Session()as db:
  db.add(ProdukAplikasiPerusahaan(company_id=C,produk='padiflow',aktif=True,warisan=False));db.add(IntegrasiProdukPerusahaan(company_id=C,kode='padiflow_teraflow',aktif=True))
  await db.flush()
  for i,role in[(1,'operator'),(2,'admin')]:db.add(AksesProdukAnggota(company_id=C,user_id=i,produk='padiflow',peran=role,aktif=True))
  await db.commit()
async def seed_supplier(c):
 source=await RO.source_ticket(c);p=await RO.payload(c,'stored','stored');z=await RO.send(c,p);tid=P.ident(z.json());p=await RO.second_payload(c,tid,False);p.update(berat_kg='5050',berat_acuan_kg='50');await RO.send(c,p,tid)
 async with Session()as db:
  rec=await RO.link_header(db,tid,source,'selesai_gudang')
  await db.execute(text("UPDATE retur_supplier SET sumber=CAST(:j AS json)WHERE id=:id"),{'id':rec,'j':json.dumps(dict(supplier='Pemasok sintetis',kode_tiket='MASUK-SINTETIS',nota='NOTA-SINTETIS'))})
  item=await db.scalar(text("INSERT INTO retur_supplier_items(retur_supplier_id,kunci_sumber,byproduct_stock_id,warehouse_id,jumlah,satuan,bobot_kg,tipe_pool,jenis_produk,snapshot) VALUES(:r,'bp:910',910,1,50,'kg',50,'byproduct','bekatul',CAST(:j AS json)) RETURNING id"),{'r':rec,'j':json.dumps(dict(kode='BP-SINTETIS',nama='Bekatul sintetis',gudang='Gudang sintetis',pemilik='Pabrik'))})
  await db.execute(text('INSERT INTO retur_supplier_aktual(item_id,jumlah,bobot_kg)VALUES(:id,20,20)'),{'id':item})
  event=await db.scalar(text("INSERT INTO peristiwa(jenis,waktu,pelaku_id,kunci_kiriman,muatan)VALUES('fixture_read',now(),2,:key,'{}'::jsonb)RETURNING id"),{'key':'fixture-supplier-'+str(uuid.uuid4())})
  await db.execute(text("INSERT INTO retur_supplier_keluar(peristiwa_id,retur_supplier_id,kode,snapshot,input_by,waktu)VALUES(:ev,:id,:code,CAST(:snap AS json),2,now())"),{'ev':event,'id':rec,'code':'RSK-SYNTH-'+str(C),'snap':json.dumps(dict(total_kg='50',verifikasi=dict(metode='otomatis')))})
  await db.execute(text("INSERT INTO retur_supplier_efektif(retur_supplier_id,versi,dibatalkan,wajib_manual)VALUES(:id,1,false,false)"),{'id':rec});await db.commit()
 return tid,rec
@asynccontextmanager
async def peer(script='supplier_effective_peer.py'):
 assert script in('supplier_effective_peer.py','linked_pk_peer.py')
 import socket
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);log=(OUT/'peer.log').open('w');p=None
 try:
  p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save'/script),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'INTERNAL_API_TOKEN':'synthetic-only'},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
  async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
   for _ in range(200):
    try:
     z=await probe.get('/_fixture_ready')
     if z.status_code==200:assert z.json()['tree']=='e296a4e5461930716a5487abc35b828647ddd7a0';break
    except httpx.HTTPError:pass
    assert p.returncode is None;await asyncio.sleep(.05)
   else:raise AssertionError('Exact PF peer not ready')
  yield origin
 finally:
  if p and p.returncode is None:p.terminate();await asyncio.wait_for(p.wait(),12)
  log.close();sock.close()
async def all_state():
 # Includes every business table. Reads must cause no stock, audit, receipt or identity mutation.
 async with B.engine.connect()as db:
  data={}
  for name in await db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public'ORDER BY tablename")):
   assert name.replace('_','').isalnum();data[name]=list((await db.execute(text('SELECT count(*),md5(coalesce(string_agg(md5(row_to_json(x)::text),\'\'ORDER BY md5(row_to_json(x)::text)),\'\'))FROM "'+name+'"x'))).one())
  return data
async def pair():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);tid,rec=await seed_supplier(c);raw=await V.raw(tid)
  async with peer()as origin:
   old=KP.settings;KP.settings=replace(old,produksi_api_url=origin,produksi_api_token='synthetic-only',produksi_web_url=origin)
   try:
    if os.getenv('SAVE_PHASE')!='browser':
     before=await all_state()
     for aid in(11,12):
      data=await KP.detail_retur_supplier(tid,aid);assert data['pencatatan_efektif']['total_kg'].startswith('20')and data['penyelesaian']['total_kg']=='50'
      async with Session()as db:status,out=RS.periksa(data,await db.get(T,tid))
      assert status=='selesai_gudang'and out['efektif']['total_kg']==20 and out['penyelesaian']['total_kg']==50;record('exact-live-PF-HTTP-authority-to-consumer-optional-effective-field',actor=aid)
     assert await all_state()==before and await V.raw(tid)==raw;record('all-business-tables-readonly-through-both-roles',tables=len(before))
     for cancelled,where in[(False,None),(True,'di_luar'),(True,'kembali')]:
      async with Session()as db:await db.execute(text('UPDATE retur_supplier_efektif SET dibatalkan=:v,keberadaan=:k WHERE retur_supplier_id=:id'),{'v':cancelled,'k':where,'id':rec});await db.commit()
      before=await all_state();z=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert z.status_code==200 and 'data-retur-efektif'in z.text and 'bukan bacaan timbangan baru'in z.text and '20,00 kg'in z.text and '50,00 kg'in z.text,z.text[-100:];assert await all_state()==before and await V.raw(tid)==raw;record('effective-quantity-admin-cancel-and-location-not-physical-receipt',cancelled=cancelled,where=where)
     os.environ['TERAFLOW_READ_RETUR_EFEKTIF']='0'
     try:z=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert 'data-retur-efektif'not in z.text and 'Pembaca pencatatan efektif sedang dinonaktifkan'in z.text
     finally:os.environ['TERAFLOW_READ_RETUR_EFEKTIF']='1'
     record('reader-flag-off-retains-historical-figures')
    # Browser follows the normal History/detail fallback entry point; GET only.
    from playwright.async_api import async_playwright,expect
    async with A.fixture_server()as tf:
     async with async_playwright()as pw:
      browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
      try:
       for width in((390,1280)if C==41 and os.getenv('SAVE_PHASE')=='browser'else()):
        ctx=await TR.context(browser,tf,width);page=await ctx.new_page();writes=[];errors=[];page.on('request',lambda q:writes.append(q.url)if q.method!='GET'else None);page.on('pageerror',lambda e:errors.append(str(e)))
        try:
         before=await all_state();await page.goto(tf+f'/timbangan/transaksi/{tid}');panel=page.locator('[data-retur-efektif]');await expect(panel).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible();await expect(panel).to_contain_text('20,00 kg');await panel.scroll_into_view_if_needed();assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');await page.screenshot(path=str(OUT/f'effective-{width}.png'),full_page=True);await page.reload();await expect(panel).to_be_visible();assert not writes and not errors and await all_state()==before;record('normal-operator-detail-entry-readonly-HP-desktop-reload',width=width)
        finally:await ctx.close()
      finally:await browser.close()
   finally:KP.settings=old
async def partial_case():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  from hmu_core import Warehouse,PenempatanGudang
  async with Session()as db:
   db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang penerimaan sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
  # Partial Return from a different 50kg sale; recorded physical measurement already exists.
  # Audit only the existing PF service, not a new TF writer for bulk/no-bag cases.
  from return_incoming_entry import payload,send
  p=await payload(c,'stored','stored',jumlah_karung='0',tara_per_karung_kg='0',tara_lain_kg='0',berat_acuan_kg='20');z=await send(c,p);partial_id=P.ident(z.json())
  original=await V.raw(partial_id);guard=await B.payload(c,partial_id,aksi='selesai',berat_kg='14980',jumlah_karung='0',berat_acuan_kg='20',waktu=X.STAMP);held=await B.post(c,partial_id,guard);assert held.status_code==422 and await V.raw(partial_id)==original;record('manual-Return-bulk-zero-bag-finalization-held-without-fabricated-bags',http=422)
  async with Session()as db:
   t=await db.get(T,partial_id);t.timbang2_kg=14980;t.berat_barang_kg=20;t.netto_timbangan_kg=20;t.berat_bermuatan_kg=15000;t.berat_kosong_kg=14980;t.berat_acuan_kg=20;t.jumlah_karung=0;t.total_tara_kg=0;t.status_tiket='SELESAI';t.status_kontrol='SESUAI';await db.commit()
  file=ROOT/'tools'/f'partial-{C}.json';file.write_text(json.dumps(dict(ticket=partial_id)))
  try:
   p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/supplier_effective_peer.py'),env={**os.environ,'PARTIAL_FIXTURE':str(file)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);data,_=await p.communicate();(OUT/'partial.log').write_bytes(data);assert p.returncode==0,data.decode()[-2200:];result=json.loads(data.decode().split('RESULT=')[-1]);record('synthetic-20kg-return-of-50kg-original-kept-one-PF-receipt',**result)
  finally:file.unlink(missing_ok=True)
async def compatibility():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);tid,rec=await seed_supplier(c)
  async with peer()as origin:
   old=KP.settings;KP.settings=replace(old,produksi_api_url=origin,produksi_api_token='synthetic-only')
   try:
    data=await KP.detail_retur_supplier(tid,11)
    import subprocess,types
    code=subprocess.check_output(['git','show','a51685f24a2009ac395bd8722f46420ffbc21b80:app/timbangan/rincian_supplier.py'],text=True);legacy=types.ModuleType('exact106_supplier');exec(compile(code,'exact106_supplier.py','exec'),legacy.__dict__)
    async with Session()as db:status,out=legacy.periksa(data,await db.get(T,tid))
    assert status=='selesai_gudang'and 'efektif'not in out and out['penyelesaian']['total_kg']==50;record('exact106-reader-accepts-new-optional-payload-with-historical-output')
    async with Session()as db:await db.execute(text('UPDATE retur_supplier_efektif SET versi=0 WHERE retur_supplier_id=:id'),{'id':rec});await db.commit()
    before=await all_state();data=await KP.detail_retur_supplier(tid,11);assert 'pencatatan_efektif'not in data
    z=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert z.status_code==200 and 'data-retur-efektif'not in z.text and await all_state()==before;record('legacy-peer-without-optional-effective-keeps-previous-panel')
    async with Session()as db:await db.execute(text('UPDATE hmu_member_products SET aktif=false WHERE company_id=:co AND user_id=1 AND produk=\'padiflow\''),{'co':C});await db.commit()
    before=await all_state();z=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert z.status_code==200 and 'dibatasi oleh izin akun'in z.text and 'data-retur-efektif'not in z.text and await all_state()==before;record('actual-PF-product-role-revoked-no-data-leak-no-read-side-effects')
   finally:KP.settings=old
async def transfer_control():
 p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/supplier_effective_peer.py'),env={**os.environ,'TRANSFER_FIXTURE':'1'},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
 data,_=await p.communicate();(OUT/'transfer-control.log').write_bytes(data);assert p.returncode==0,data.decode()[-3000:]
 record('PF-direct-transfer-100-approval-60-retry-40-no-weighing-ticket',**json.loads(data.decode().split('RESULT=')[-1]))
async def bulk_writer():
 from bulk_writer_entry import run
 results.extend(await run())
async def bulk_extended():
 from bulk_extended_entry import run
 results.extend(await run(os.environ['SAVE_PHASE']))
async def bulk_variants():
 from bulk_variants_entry import run
 results.extend(await run())
async def linked_shipping():
 from linked_shipping_entry import run
 results.extend(await run())
async def linked_pk():
 from linked_pk_entry import run
 results.extend(await run())
async def linked_fences():
 from linked_readers_fences import run
 results.extend(await run())
async def supplier_detail():
 from supplier_detail_entry import run
 results.extend(await run())
async def customer_detail():
 from customer_detail_entry import run
 results.extend(await run())
async def main():
 try:
  await setup();await rr.mulai()
  if os.getenv('UJI_LINKED_PRINTS')=='1':
   from linked_prints_probe import install
   await install()
  if os.getenv('UJI_LINKED_READERS')=='1':
   from linked_readers_probe import install
   await install()
  phase=os.getenv('SAVE_PHASE','read');assert phase in('read','partial','compat','browser','transfer','bulk-writer','bulk-validation','bulk-race','bulk-browser','bulk-variants','linked-shipping','linked-pk','linked-fences','supplier-detail','customer-detail');await {'read':pair,'partial':partial_case,'compat':compatibility,'browser':pair,'transfer':transfer_control,'bulk-writer':bulk_writer,'bulk-validation':bulk_extended,'bulk-race':bulk_extended,'bulk-browser':bulk_extended,'bulk-variants':bulk_variants,'linked-shipping':linked_shipping,'linked-pk':linked_pk,'linked-fences':linked_fences,'supplier-detail':supplier_detail,'customer-detail':customer_detail}[phase]()
  if os.getenv('UJI_LINKED_READERS')=='1':
   from linked_readers_probe import finish
   await finish()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,beta=False,physical_scale=False,pf_tree='e296a4e5461930716a5487abc35b828647ddd7a0'),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
