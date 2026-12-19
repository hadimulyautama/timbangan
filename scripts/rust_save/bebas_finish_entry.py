"""Queued BEBAS finish delta; distinguish two-weigh tickets from once-weigh completion."""
import os,sys,asyncio,json,hashlib,base64,hmac,socket,uuid
from datetime import timedelta,date
from pathlib import Path
import httpx
from sqlalchemy import text,select,func
import entry as B
ROOT,OUT,C=B.ROOT,B.OUT,B.C
Session,engine,rr=B.Session,B.engine,B.rr
T,K=B.TimbanganTransaksi,B.TimbanganKiriman
results=[];baseline={}
def record(case,**e):results.append(dict(case=case,**e))
async def seed():
 await B.seed()
 from app.models import Pelanggan
 from app.timbangan.models import TimbanganTaraStandar
 async with Session()as db:
  for i in [1,2]:db.add(Pelanggan(id=i,nama_pelanggan='Pemilik sintetis '+str(i),kledo_contact_id=600+i))
  db.add(TimbanganTaraStandar(id=1,supplier_id=1,jenis_kode='BEBAS',jumlah_sampel=10,total_berat_kg=1.234,tara_per_karung_kg=.1234,berlaku_mulai=date(2020,1,1),status='DIGANTI'));await db.commit()
async def ticket(customer=1):
 async with Session()as db:
  a=await db.get(B.TimbanganAkun,101)
  t=await B.service.simpan_timbang_pertama(db,akun=a,data=B.service.InputTimbang(kunci=str(uuid.uuid4()),arah='BEBAS',jenis_kode='BEBAS',cara_timbang='DUA_KALI',berat_kg=15000,supplier_id=customer or 1,nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis',tara_lain_kg=1.2345,muatan=[B.service.InputMuatan(jenis_kode='BEBAS',jumlah_karung=200,tara_per_karung_kg=.1234),B.service.InputMuatan(jenis_kode='BEBAS',jumlah_karung=5,tara_per_karung_kg=.4321)]))
  t.timbang1_waktu-=timedelta(minutes=10)
  # Owned historical fixture: old references are not created/edited by the new UI.
  for i,m in enumerate(t.muatan):m.nomor_acuan='REF-HIST-'+str(i);m.berat_acuan_kg=777.7777+i;m.catatan='Metadata historis sintetis'
  t.muatan[0].tara_standar_id=1
  if customer is None:t.pelanggan_id=None;t.pihak_nama='Pihak historis sintetis'
  await db.commit();ident=t.id
 async with Session()as fresh:
  t=await fresh.get(T,ident);baseline[ident]=dict(tara=str(t.tara_lain_kg),first_time=t.timbang1_waktu.isoformat(),meta=[{k:str(getattr(m,k))for k in ['nomor_acuan','berat_acuan_kg','tara_standar_id','catatan']}for m in t.muatan])
 return ident
async def payload(c,id,**changes):
 p=await B.payload(c,id);p={k:v for k,v in p.items()if k not in ('berat_acuan_kg','nomor_acuan')};p.update(tara_per_karung_kg='0.1234',aksi='selesai');p.update(changes);return p
async def stable(id,customer):
 async with Session()as db:
  t=await db.get(T,id);assert t.arah==t.jenis_kode=='BEBAS'and not t.jasa and t.supplier_id is None and t.jasa_id is None and t.pelanggan_id==customer
  assert len(t.muatan)==2 and t.muatan[0].tara_standar_id==1 and t.muatan[1].nomor_acuan=='REF-HIST-1'
  assert str(t.tara_lain_kg)==baseline[id]['tara'] and t.timbang1_waktu.isoformat()==baseline[id]['first_time']
  actual=[{k:str(getattr(m,k))for k in ['nomor_acuan','berat_acuan_kg','tara_standar_id','catatan']}for m in t.muatan]
  assert actual==baseline[id]['meta'],(id,customer,actual,baseline[id]['meta'])
 s=await B.snapshot(id);assert s['timbang1_kg']=='15000.0'and s['process']['jenis_pemilik']=='pabrik'and s['process']['id_pemilik']is None;return s

async def once_ticket():
 async with Session()as db:
  a=await db.get(B.TimbanganAkun,101)
  t=await B.service.simpan_timbang_pertama(db,akun=a,data=B.service.InputTimbang(kunci=str(uuid.uuid4()),arah='BEBAS',jenis_kode='BEBAS',cara_timbang='SEKALI',berat_kg=5000,supplier_id=1,nama_sopir='Sopir sintetis',muatan=[B.service.InputMuatan(jenis_kode='BEBAS',jumlah_karung=200,tara_per_karung_kg=.1234)]));await db.commit()
  assert t.status_tiket=='SELESAI'and t.timbang2_kg is None;return t.id
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  for customer,opts in [(1,{}),(None,{'jumlah_karung':'0','tara_per_karung_kg':'0'}),(2,{'berat_kg':'2500'}),(1,{'berat_kg':'5000.0005','tara_per_karung_kg':'0.12345'}),(2,{'jumlah_karung':'','tara_per_karung_kg':''})]:
   left,right=await ticket(customer),await ticket(customer);a,b=await payload(c,left,**opts),await payload(c,right,**opts)
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS']='0';x=await B.post(c,left,a);assert x.status_code==200,x.text
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS']='1';y=await B.post(c,right,b);assert y.status_code==200 and y.headers.get('x-teraflow-second-writer')=='laravel-rust',(y.status_code,y.text)
   native,rust=await stable(left,customer),await stable(right,customer);assert native==rust,(opts,native,rust)
   assert rust['status_tiket']=='SELESAI'and rust['checks']==0 and rust['audits'].count('SIMPAN_TIMBANG_2')==1
   record('native-rust-bebas-finish-parity',customer=customer,input=opts,exact_snapshot_equal=True,historical_refs=True,one_final_audit=True)
  for opts in [{'jumlah_karung':'-1'},{'berat_kg':'0'},{'berat_kg':'16000'}]:
   id=await ticket();p=await payload(c,id,**opts);before=await B.snapshot(id);z=await B.post(c,id,p)
   assert z.status_code==422 and await B.snapshot(id)==before,z.text
   async with Session()as db:assert await db.get(K,p['kunci'])is None
   record('invalid-final-values',input=opts,http=422,no_write=True)
  id=await ticket();p=await payload(c,id);replies=await asyncio.gather(*(B.post(c,id,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==replies[0].json()for z in replies),[(z.status_code,z.text)for z in replies]
  snap=await stable(id,1);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1 and snap['checks']==0
  assert (await B.post(c,id,{**p,'berat_kg':'5010'})).status_code==409 and await B.snapshot(id)==snap
  os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS']='0';z=await B.post(c,id,p);assert z.status_code==200 and z.json()==replies[0].json()and await B.snapshot(id)==snap
  os.environ['TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS']='1'
  f=ROOT/'tools'/f'bebas-finish-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=replies[0].json())))
  try:
   child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_finish_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release71-reader')});assert await child.wait()==0
  finally:f.unlink(missing_ok=True)
  assert await B.snapshot(id)==snap;record('parallel-retry-conflict-flag-exact71',parallel=4,one_final_audit=True,receipt_equal=True,schema_retained=True)
  same={**p,'kunci':str(uuid.uuid4())};z=await B.post(c,id,same);assert z.status_code==200 and await B.snapshot(id)==snap,z.text
  changed={**same,'kunci':str(uuid.uuid4()),'berat_kg':'5010'};z=await B.post(c,id,changed);assert z.status_code==422 and await B.snapshot(id)==snap,z.text
  record('completed-ticket-new-key-canonical-comparator',identical_no_second_audit=True,changed_http=422,same_ticket=True)
  id=await ticket();a,b=await payload(c,id),await payload(c,id,berat_kg='5010');replies=await asyncio.gather(B.post(c,id,a),B.post(c,id,b));codes=sorted(z.status_code for z in replies)
  assert codes in ([200,409],[200,422]),[(z.status_code,z.text)for z in replies];assert (await stable(id,1))['audits'].count('SIMPAN_TIMBANG_2')==1
  record('two-keys-one-ticket-concurrent',statuses=codes,one_final_audit=True)
  id=await ticket();p=await payload(c,id);original=rr._KLIEN.post
  async def lost(*a,**kw):
   z=await original(*a,**kw);assert z.status_code==200,z.text
   raise httpx.ReadTimeout('synthetic committed acknowledgement lost')
  rr._KLIEN.post=lost
  try:z=await B.post(c,id,p);assert z.status_code==503,z.text
  finally:rr._KLIEN.post=original
  snap=await stable(id,1);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1;assert (await B.post(c,id,p)).status_code==200 and await B.snapshot(id)==snap
  record('commit-ack-lost',initial_http=503,retry_http=200,one_final_audit=True)
  for change in ["pelanggan_id=2","status_transaksi='VOID'"]:
   id=await ticket();p=await payload(c,id);original=rr._KLIEN.post
   async def stale(*a,**kw):
    async with Session()as db:await db.execute(text('UPDATE timbangan_transaksi SET '+change+',updated_at=now() WHERE id=:id'),{'id':id});await db.commit()
    return await original(*a,**kw)
   rr._KLIEN.post=stale
   try:z=await B.post(c,id,p);assert z.status_code==409,z.text
   finally:rr._KLIEN.post=original
   async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None and await db.get(K,p['kunci'])is None
   record('owner-status-stale',change=change,http=409,no_partial_write=True)
  id=await ticket();p=await payload(c,id);before=await B.snapshot(id)
  async with Session()as db:
   code=await db.scalar(text('SELECT kode FROM timbangan_transaksi WHERE id=:id'),{'id':id})
   await db.execute(text("CREATE FUNCTION fixture_fail_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.entitas_id='"+code+"' AND NEW.aksi='SIMPAN_TIMBANG_2' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_audit()'));await db.commit()
  z=await B.post(c,id,p);assert z.status_code==503 and await B.snapshot(id)==before,z.text
  async with Session()as db:
   assert await db.get(K,p['kunci'])is None
   await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_audit()'));await db.commit()
  assert (await B.post(c,id,p)).status_code==200;record('audit-failure-atomic-rollback',same_key_retry=True)
  id=await ticket();p=await payload(c,id);original=rr._KLIEN.post
  async def forbidden(*a,**kw):raise AssertionError('plain BEBAS must remain Native')
  rr._KLIEN.post=forbidden
  try:z=await c.post(f'/timbangan/tiket/{id}',data=p);assert z.status_code==303,z.text
  finally:rr._KLIEN.post=original
  record('plain-native-before-dispatch',http=303)
  id=await ticket();p=await payload(c,id)
  async with Session()as db:
   t=await db.get(T,id);rule=json.loads(t.aturan_snapshot);rule['acuan']='NOTA';t.aturan_snapshot=json.dumps(rule);await db.commit()
  z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')is None,z.text
  record('changed-original-rule-native',before_dispatch=True)
  binary=os.environ['TERAFLOW_RUST_BIN'];await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release71-reader')
  try:
   await rr.mulai();assert not rr._KEMAMPUAN.get('second_bebas_save_v1');id=await ticket();p=await payload(c,id);z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')is None,z.text
   id=await ticket();p=await payload(c,id,aksi='sementara');z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust',z.text
  finally:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
  record('actual71-sidecar-native-finish-rust-draft',before_dispatch=True)
  flags=['TERAFLOW_RUST_SIMPAN_KEDUA','TERAFLOW_RUST_SIMPAN_SEMENTARA','TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA','TERAFLOW_RUST_SIMPAN_KEDUA_JASA','TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS']
  for n in flags:os.environ[n]='0'
  id=await ticket();p=await payload(c,id);z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust',z.text
  for n in flags:os.environ[n]='1'
  record('only-bebas-finish-enabled',rust=True)
  id=await ticket();p=await payload(c,id);before=await B.snapshot(id);original=rr._KLIEN.post
  async def foreign(*args,**kw):
   headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C
   raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await B.post(c,id,p);assert z.status_code==403 and await B.snapshot(id)==before,z.text
  finally:rr._KLIEN.post=original
  record('signed-foreign-company',http=403,no_write=True)
  async def revoked(*args,**kw):
   async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   return await original(*args,**kw)
  rr._KLIEN.post=revoked
  try:z=await B.post(c,id,p);assert z.status_code==403 and await B.snapshot(id)==before,z.text
  finally:
   rr._KLIEN.post=original
   async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
  record('access-revoked-after-plan',http=403,no_write=True)
  id=await ticket(None);p=await payload(c,id);before=await B.untouched_tables()
  async with Session()as db:count=await db.scalar(select(func.count()).select_from(T))
  assert (await B.post(c,id,p)).status_code==200 and await B.untouched_tables()==before
  async with Session()as db:assert await db.scalar(select(func.count()).select_from(T))==count
  record('no-other-table-or-ticket-write',unchanged_tables=len(before))
  id=await B.ticket();p=await B.payload(c,id);z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust',z.text
  record('regular-finish-regression',rust=True)
  once=await once_ticket();before=await B.snapshot(once);p={**p,'kunci':str(uuid.uuid4())};original=rr._KLIEN.post;rr._KLIEN.post=forbidden
  try:z=await B.post(c,once,p);assert z.status_code==422 and await B.snapshot(once)==before,z.text
  finally:rr._KLIEN.post=original
  record('once-weigh-completed-at-first-remains-native',post_second_http=422,no_second_measure_or_audit=True)
async def boundaries():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  id=await ticket();p=await payload(c,id);original=rr._KLIEN.post
  async def changed_rule(*a,**kw):
   async with Session()as db:
    t=await db.get(T,id);rule=json.loads(t.aturan_snapshot);rule['acuan']='NOTA';t.aturan_snapshot=json.dumps(rule);await db.commit()
   return await original(*a,**kw)
  rr._KLIEN.post=changed_rule
  try:r=await B.post(c,id,p);assert r.status_code==409,r.text
  finally:rr._KLIEN.post=original
  async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None and await db.get(K,p['kunci'])is None
  record('original-rule-changed-after-plan',http=409,no_partial_write=True)
  id=await B.ticket();p=await B.payload(c,id,aksi='selesai');before=await B.snapshot(id);original=rr._KLIEN.post
  async def wrong_mode(*args,**kw):
   plan=json.loads(kw['json']['payload']);plan['bebas']=True;plan['inspection']=False;wire=json.dumps(plan,separators=(',',':'),allow_nan=False);kw['json']={'payload':wire}
   from app.timbangan.timbang_kedua.write.writer import proof
   kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(wire.encode()).hexdigest()});return await original(*args,**kw)
  rr._KLIEN.post=wrong_mode
  try:r=await B.post(c,id,p);assert r.status_code==409 and await B.snapshot(id)==before,r.text
  finally:rr._KLIEN.post=original
  record('bebas-mode-regular-ticket-rejected-by-rust',http=409,no_write=True)


  once=await once_ticket();id=await ticket();p=await payload(c,id);before=await B.snapshot(once);original=rr._KLIEN.post
  async def once_mode(*a,**kw):
   plan=json.loads(kw['json']['payload']);plan['id']=once;plan['path']=f'/timbangan/tiket/{once}'
   from app.timbangan.timbang_kedua.write.writer import proof,SNAP_SQL
   async with Session()as db:plan['snapshot']=json.loads(await db.scalar(text(SNAP_SQL),{'id':once}))
   wire=json.dumps(plan,separators=(',',':'),allow_nan=False);kw['json']={'payload':wire};kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(wire.encode()).hexdigest()});return await original(*a,**kw)
  rr._KLIEN.post=once_mode
  try:z=await B.post(c,id,p);assert z.status_code==409 and await B.snapshot(once)==before,z.text
  finally:rr._KLIEN.post=original
  async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None and await db.get(K,p['kunci'])is None
  record('rust-receiver-rejects-once-weigh-ticket',http=409,no_write=True)

async def plain_bebas(browser,origin):
 from playwright.async_api import expect
 os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='0';id=await ticket();ctx=await browser.new_context(viewport={'width':390,'height':844},java_script_enabled=False);page=await ctx.new_page()
 await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
 original=rr._KLIEN.post
 try:
  await page.goto(origin+f'/timbangan/tiket/{id}?mode=native');await page.locator('[name="berat_kg"]').fill('5000')
  async def no_write(*a,**kw):raise AssertionError('no-JS BEBAS must select Native before POST')
  rr._KLIEN.post=no_write;await page.locator('button[value="selesai"]').click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**')
  s=await stable(id,1);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_2')==1
  await page.screenshot(path=str(OUT/'native-no-js-detail.png'),full_page=True)
  record('plain-bebas-no-js-browser',width=390,native_before_dispatch=True,one_final_audit=True,detail=True)
 finally:rr._KLIEN.post=original;await ctx.close()

async def browser_flow():
 import uvicorn
 from playwright.async_api import async_playwright,expect
 from app.timbangan import format as fmt
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
 while not server.started:await asyncio.sleep(.02)
 profiles=[]
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
    os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1'
    customer=1 if width==390 else None;once=await once_ticket();id=await ticket(customer);path=f'/timbangan/tiket/{id}';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda r:r.abort());await ctx.route('https://fonts.gstatic.com/**',lambda r:r.abort());page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     await page.goto(origin+'/timbangan/tiket');await expect(page.locator(f'a[href="/timbangan/tiket/{once}"]')).to_have_count(0);await page.locator(f'a[href="{path}"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
     if mode=='react':await expect(page.locator('[data-fw-hasil]')).to_be_visible()
     await expect(page.locator('body')).to_contain_text('Pemilik sintetis 1'if customer else'Pihak historis sintetis');assert await page.locator('[name="nomor_acuan"]').count()==0
     await page.locator('[name="berat_kg"]').fill('5.000')
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:await page.locator('button[value="sementara"]').click()
     response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust',(response.status,await response.text())
     await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=**');await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");s=await stable(id,customer);assert s['status_tiket']=='TERBUKA'and s['berat_barang_kg']=='None'and s['cargo'][0]['nomor_acuan']=='REF-HIST-0'
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-temporary.png'),full_page=False)
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:await page.locator('button[value="selesai"]').click()
     response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust'
     await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');s=await stable(id,customer);await expect(page.locator('body')).to_contain_text(fmt.kg(float(s['berat_barang_kg'])));await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
     assert s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1 and not errors,errors
     profiles.append(dict(mode=mode,width=width,customer=customer,temporary_rust=True,finish_rust=True,historical_refs=True,one_history_ticket=True))
    except Exception:
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content());raise
    finally:await ctx.close()
   if C==41:await plain_bebas(browser,origin)
   await browser.close()
  record('browser-bebas-finish-to-detail',profiles=profiles,physical_scale=False)
 finally:server.should_exit=True;await task;sock.close()
async def cutover():
 import uvicorn,shutil
 shutil.copytree(ROOT/'frontend/dist',ROOT/'tools/native71/frontend/dist',dirs_exist_ok=True)
 from playwright.async_api import async_playwright,expect
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
 id=await ticket();path=f'/timbangan/tiket/{id}';old=None;server=None;task=None
 os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1'
 async def candidate_build():return {'commit':'candidate'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 log=(OUT/'cutover-old71.log').open('w')
 try:
  old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_finish_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release71-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
  async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=1)as probe:
   for _ in range(150):
    try:
     r=await probe.get('/__fixture_build')
     if r.status_code==200:assert r.json()['commit']=='8b2bc533d0ec87e0d81994b814c437428e56f784';break
    except httpx.HTTPError:pass
    assert old.returncode is None;await asyncio.sleep(.05)
   else:raise AssertionError('old70 fixture did not start')
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
   page=await ctx.new_page()
   try:
    await page.goto(origin+'/timbangan/tiket');await page.locator(f'a[href="{path}"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
    await expect(page.locator('[data-fw-hasil]')).to_be_visible()
    await page.locator('[name="berat_kg"]').fill('5.000');key=await page.locator('[name="kunci"]').input_value();doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
    await ctx.set_offline(True);await page.locator('button[value="selesai"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
    queued=await page.evaluate('window.timbanganLuring.antrean()');assert queued[0]['kunci']==key
    async with Session()as db:assert (await db.get(T,id)).timbang2_kg is None
    old.terminate();await asyncio.wait_for(old.wait(),12);old=None
    server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
    while not server.started:await asyncio.sleep(.02)
    async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate'
    async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:
     await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
    response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust',(response.status,await response.text())
    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
    assert await page.evaluate('window.__fixtureDocument')==doc
    rows=await page.evaluate('window.timbanganLuring.antrean()');assert rows[0]['kunci']==key
    snap=await stable(id,1);assert snap['status_tiket']=='SELESAI'and snap['audits'].count('SIMPAN_TIMBANG_2')==1 and snap['cargo'][0]['nomor_acuan']=='REF-HIST-0'
    await page.screenshot(path=str(OUT/'cutover-same-tab-confirmed.png'),full_page=False)
    await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=**')
    record('exact71-bebas-finish-offline-same-tab-cutover',old_commit='8b2bc533d0ec87e0d81994b814c437428e56f784',old_source_and_binary=True,old_frontend='react',old_tested_assets=True,queued_before_update=True,document_unchanged_until_ack=True,origin_same=True,same_key=True,new_rust_http=200,one_audit=True,same_ticket_completed=True,historical_refs=True)
   finally:await ctx.close();await browser.close()
 finally:
  if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
  if server:server.should_exit=True
  if task:await task
  log.close();sock.close()

async def ack_browser():
 import uvicorn
 from playwright.async_api import async_playwright,expect
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]));original=rr._KLIEN.post
 while not server.started:await asyncio.sleep(.02)
 os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1';id=await ticket();path=f'/timbangan/tiket/{id}'
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);page=await ctx.new_page()
   try:
    await page.goto(origin+'/timbangan/tiket');await page.locator(f'a[href="{path}"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('[data-fw-hasil]')).to_be_visible();await page.locator('[name="berat_kg"]').fill('5.000');key=await page.locator('[name="kunci"]').input_value();doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
    async def lost(*a,**kw):
     z=await original(*a,**kw)
     if a[0]=='/api/v1/timbang-kedua/simpan':
      assert z.status_code==200,z.text
      raise httpx.ReadTimeout('synthetic browser committed ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+path)as pending:await page.locator('button[value="selesai"]').click()
    response=await pending.value;assert response.status==503;rr._KLIEN.post=original
    await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();rows=await page.evaluate('window.timbanganLuring.antrean()');assert len(rows)==1 and rows[0]['kunci']==key and rows[0]['status']!='terkirim';assert await page.evaluate('window.__fixtureDocument')==doc
    snap=await stable(id,1);assert snap['status_tiket']=='SELESAI'and snap['audits'].count('SIMPAN_TIMBANG_2')==1;await page.screenshot(path=str(OUT/'react-390-ack-pending.png'),full_page=False)
    async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+path)as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    response=await pending.value;assert response.status==200 and (await response.json())['kunci']==key
    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await B.snapshot(id)==snap
    await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await page.screenshot(path=str(OUT/'react-390-ack-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
    record('browser-committed-ack-lost-manual-sync',mode='react',width=390,initial_http=503,retry_http=200,same_key=True,one_final_audit=True,same_ticket_detail_history=True)
   finally:await ctx.close();await browser.close()
 finally:rr._KLIEN.post=original;server.should_exit=True;await task;sock.close()

async def main():
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('second_bebas_save_v1')is True
  phase=os.getenv('SAVE_PHASE')
  if phase=='ack-browser':await ack_browser()
  elif phase=='boundaries':await boundaries()
  elif phase=='cutover':await cutover()
  else:
   if phase!='browser':await transactions()
   (OUT/f'transactions-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False),indent=2))
   if phase!='transactions':await browser_flow()
   if C==41 and phase!='transactions':await cutover()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False),indent=2))
 finally:await rr.tutup();await engine.dispose()
asyncio.run(main())
