"""Narrow queued BEBAS/SEKALI insert: canonical parity and transaction evidence."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select,func
import entry as B
ROOT,OUT,C=B.ROOT,B.OUT,B.C
Session,engine,rr=B.Session,B.engine,B.rr
T,K=B.TimbanganTransaksi,B.TimbanganKiriman
PATH='/timbangan/timbang/BEBAS';FLAG='TERAFLOW_RUST_SIMPAN_BEBAS_SEKALI';results=[]
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps({'outcome':'IN_PROGRESS','company':C,'cases':results,'production':False},indent=2))
async def seed():
 await B.seed()
 from app.models import Pelanggan
 from app.timbangan.models import TimbanganSopir
 from app.timbangan.sopir import normalisasi_nama
 async with Session()as db:
  for i in [1,2]:db.add(Pelanggan(id=i,nama_pelanggan='Pemilik sintetis '+str(i),kledo_contact_id=600+i))
  db.add(TimbanganSopir(id=910,nama='Sopir sintetis',kunci_nama=normalisasi_nama('Sopir sintetis')[1]));await db.commit()
  for sql in ["INSERT INTO jasa(id,kode,pelanggan_id,status,hasil_ditahan,dibuat_oleh_id) VALUES(910,'JAS-SYNTHETIC',1,'berjalan','sekam,bekatul',1)","INSERT INTO byproduct_stock(id,jenis_produk,source_type,berat_kg,tanggal,waktu,status,input_by,warehouse_id,jasa_id) VALUES(910,'bekatul','polishing',1000,CURRENT_DATE,now(),'tersedia',1,1,NULL),(911,'bekatul','polishing',250,CURRENT_DATE,now(),'tersedia',1,1,910)","INSERT INTO outgoing_records(id,kode,pelanggan_id,nama_pembeli,tanggal,waktu,input_by,status,warehouse_id) VALUES(910,'OUT-SYNTHETIC',1,'Penerima sintetis',CURRENT_DATE,now(),1,'dimuat',1)","INSERT INTO outgoing_items(id,outgoing_record_id,item_type,jenis_byproduct,berat_perintah_kg,berat_kg) VALUES(910,910,'byproduct_curah','bekatul',200,100)"]:
   await db.execute(text(sql))
  cycle=str(uuid.uuid4());key=str(uuid.uuid4())
  await db.execute(text("INSERT INTO pengiriman_siklus_timbang(id,company_id,perintah_id,urutan,versi,status,dibuat_oleh) VALUES(:id,:c,910,1,0,'menunggu_binding',1)"),{'id':cycle,'c':C})
  await db.execute(text("INSERT INTO jejak_siklus_timbang(company_id,kunci,siklus_id,operasi,sidik_permintaan,pelaku_id,permintaan,hasil) VALUES(:c,:key,:cycle,'snapshot',:fp,1,CAST(:p AS json),CAST(:h AS json))"),{'c':C,'key':key,'cycle':cycle,'fp':'1'*64,'p':'{"synthetic":true}','h':'{"receipt":"synthetic-existing"}'});await db.commit()
async def payload(c,**changes):
 r=await c.get(PATH+'?mode=native');assert r.status_code==200,r.text[:300];key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',r.text).group(1)
 p=dict(kunci=key,berat_kg='5000',cara_timbang='SEKALI',supplier_id='1',jumlah_karung='100',tara_per_karung_kg='0.1234',tara_lain_kg='1.2345',nomor_polisi='',nama_sopir='Sopir sintetis',nomor_acuan='',berat_acuan_kg='0',waktu=B.sekarang().strftime('%Y-%m-%dT%H:%M'),catatan='Bukti sintetis');p.update(changes);return p
async def post(c,p,**headers):return await c.post(PATH,data=p,headers={'x-timbangan-kiriman':p['kunci'],'x-timbangan-akun':'101',**headers})
def ident(answer):return int(answer['tujuan'].split('?')[0].rsplit('/',1)[1])
async def state(id):
 async with Session()as db:
  t=await db.get(T,id);assert t and t.arah==t.jenis_kode=='BEBAS'and t.cara_timbang=='SEKALI'and t.status_tiket=='SELESAI'and t.status_transaksi=='AKTIF'and not t.jasa and t.jasa_id is None and t.supplier_id is None
  assert t.timbang2_kg is None and t.timbang2_waktu is None and t.timbang2_petugas_id==101
  assert t.nomor_polisi is None and t.nama_sopir=='Sopir sintetis' and t.kendaraan_id is None
  data={c.name:str(getattr(t,c.name))for c in T.__table__.columns if c.name not in ('id','kode','kunci_kiriman','created_at','updated_at','timbang1_waktu_sistem','dikirim_pada')}
  data['cargo']=[{c.name:str(getattr(m,c.name))for c in m.__table__.columns if c.name not in ('id','transaksi_id')}for m in t.muatan]
  data['audit']=[dict(aksi=x.aksi,ringkasan=x.ringkasan,sesudah=json.loads(x.nilai_sesudah))for x in(await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.entitas=='transaksi',B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
  data['process']=(await B.snapshot(id))['process'];assert len(data['audit'])==1 and data['audit'][0]['aksi']=='SIMPAN_TIMBANG_1'and data['process']['jenis_pemilik']=='pabrik'and data['process']['id_pemilik']is None
  return data
async def counts(key=None):
 async with Session()as db:
  d={}
  for n in ['timbangan_transaksi','timbangan_audit','timbangan_muatan','proses_terpadu','timbangan_kiriman']:
   d[n]=await db.scalar(text('SELECT count(*) FROM '+n))
  d['number']=json.loads(await db.scalar(text("SELECT coalesce(jsonb_agg(to_jsonb(n) ORDER BY awalan,tanggal,perangkat),'[]'::jsonb)::text FROM timbangan_nomor n")))
  return d
async def outside():
 d=await B.untouched_tables();d.pop('timbangan_nomor');return d
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  for opts in [{},{'supplier_id':'2','tara_per_karung_kg':'0','tara_lain_kg':'0'},{'berat_kg':'5000.0005','tara_per_karung_kg':'0.12345'},{'jumlah_karung':'101','tara_lain_kg':'2.3456'}]:
   a,b=await payload(c,**opts),await payload(c,**opts);b['waktu']=a['waktu'];os.environ[FLAG]='0';x=await post(c,a);assert x.status_code==200,x.text
   os.environ[FLAG]='1';y=await post(c,b);assert y.status_code==200 and y.headers.get('x-teraflow-once-writer')=='laravel-rust',(y.status_code,y.text)
   left,right=await state(ident(x.json())),await state(ident(y.json()));assert left==right,(opts,left,right)
   record('native-rust-once-parity',input=opts,exact_snapshot_equal=True,one_ticket_one_audit=True,no_second_measure=True)
  for opts in [{'berat_kg':'0'},{'jumlah_karung':'0'},{'tara_lain_kg':'-1'},{'berat_kg':'1000001'}]:
   p=await payload(c,**opts);before=await counts();z=await post(c,p);assert z.status_code==422 and await counts()==before,z.text;record('invalid-input-no-write',input=opts,http=422)
  p=await payload(c);before=await counts();replies=await asyncio.gather(*(post(c,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==replies[0].json()for z in replies),[(z.status_code,z.text)for z in replies];id=ident(replies[0].json());snap=await state(id);after=await counts();assert all(after[k]==before[k]+1 for k in ['timbangan_transaksi','timbangan_audit','timbangan_muatan','proses_terpadu','timbangan_kiriman'])
  assert (await post(c,{**p,'berat_kg':'5010'})).status_code==409 and await counts()==after
  os.environ[FLAG]='0';z=await post(c,p);assert z.status_code==200 and z.json()==replies[0].json()and await state(id)==snap;os.environ[FLAG]='1'
  f=ROOT/'tools'/f'once-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=replies[0].json())))
  try:
   child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_once_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release72-reader')});assert await child.wait()==0
  finally:f.unlink(missing_ok=True)
  assert await counts()==after;record('parallel-identical-conflict-flag-exact72',parallel=4,receipt_equal=True,one_insert_audit_process=True)
  ps=[await payload(c)for _ in range(4)];zs=await asyncio.gather(*(post(c,p)for p in ps));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];ids=[ident(z.json())for z in zs];assert len(set(ids))==4
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(codes))==4;record('distinct-intents-same-customer-weight-date',unique_tickets=4,unique_numbers=4,no_fuzzy_dedup=True)
  p=await payload(c);original=rr._KLIEN.post
  async def lost(*args,**kw):
   z=await original(*args,**kw)
   if args[0]=='/api/v1/jasa-timbang/simpan-sekali':assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK lost')
   return z
  rr._KLIEN.post=lost
  try:z=await post(c,p);assert z.status_code==503,z.text
  finally:rr._KLIEN.post=original
  before=await counts();z=await post(c,p);assert z.status_code==200 and await counts()==before,z.text;await state(ident(z.json()));record('committed-ack-lost',initial_http=503,retry_http=200,one_ticket_audit=True)
  p=await payload(c);before=await counts()
  async with Session()as db:
   await db.execute(text("CREATE FUNCTION fixture_fail_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='SIMPAN_TIMBANG_1' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_audit()'));await db.commit()
  z=await post(c,p);assert z.status_code==503 and await counts()==before,z.text
  async with Session()as db:await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_audit()'));await db.commit()
  assert (await post(c,p)).status_code==200;record('rollback-insert-number-cargo-receipt-audit',same_key_retry=True,no_partial_write=True)
  for label,sql,restore,expected in [('customer',"UPDATE pelanggan SET status='nonaktif' WHERE id=1","UPDATE pelanggan SET status='aktif' WHERE id=1",409),('kind',"UPDATE timbangan_jenis SET acuan='NOTA' WHERE kode='BEBAS'","UPDATE timbangan_jenis SET acuan='TIDAK_ADA' WHERE kode='BEBAS'",409),('access',"UPDATE hmu_member_products SET aktif=false WHERE company_id="+str(C)+" AND user_id=1 AND produk='teraflow'","UPDATE hmu_member_products SET aktif=true WHERE company_id="+str(C)+" AND user_id=1 AND produk='teraflow'",403)]:
   p=await payload(c);before=await counts();original=rr._KLIEN.post
   async def stale(*args,**kw):
    if args[0]=='/api/v1/jasa-timbang/simpan-sekali':
     async with Session()as db:await db.execute(text(sql));await db.commit()
    return await original(*args,**kw)
   rr._KLIEN.post=stale
   try:z=await post(c,p);assert z.status_code==expected and await counts()==before,(label,z.status_code,z.text)
   finally:
    rr._KLIEN.post=original
    async with Session()as db:await db.execute(text(restore));await db.commit()
   record('stale-master-or-auth',kind=label,http=expected,no_write=True)
  p=await payload(c);before=await counts();original=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]=='/api/v1/jasa-timbang/simpan-sekali':
    headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,p);assert z.status_code==403 and await counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('signed-foreign-company',http=403,no_write=True)
  for label,change in [('two-weigh',lambda q:q['ticket'].update(cara_timbang='DUA_KALI')),('vehicle',lambda q:q['ticket'].update(nomor_polisi='W 123 UJ'))]:
   p=await payload(c);before=await counts();original=rr._KLIEN.post
   async def wrong_scope(*args,**kw):
    if args[0]=='/api/v1/jasa-timbang/simpan-sekali':
     plan=json.loads(kw['json']['payload']);change(plan);wire=json.dumps(plan,separators=(',',':'),allow_nan=False);kw['json']={'payload':wire}
     from app.timbangan.jasa_timbang.write.writer import proof
     kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(wire.encode()).hexdigest()})
    return await original(*args,**kw)
   rr._KLIEN.post=wrong_scope
   try:z=await post(c,p);assert z.status_code==422 and await counts()==before,z.text
   finally:rr._KLIEN.post=original
   record('receiver-scope',kind=label,http=422,no_write=True)
  p=await payload(c);before=await outside();assert (await post(c,p)).status_code==200 and await outside()==before
  async with Session()as db:
   assert (await db.scalar(text('SELECT sum(berat_kg) FROM byproduct_stock WHERE jasa_id IS NULL')))-(await db.scalar(text('SELECT sum(berat_kg) FROM outgoing_items')))==900
   assert await db.scalar(text('SELECT sum(berat_kg) FROM byproduct_stock WHERE jasa_id=910'))==250
  record('padiflow-populated-data-unchanged',outside_tables=len(before),stock_factory_kg=900,stock_customer_kg=250,order_kg=200,recorded_loaded_kg=100)
  p=await payload(c);original=rr._KLIEN.post
  async def forbidden(*args,**kw):
   if args[0]=='/api/v1/jasa-timbang/simpan-sekali':raise AssertionError('must choose Native before POST')
   return await original(*args,**kw)
  rr._KLIEN.post=forbidden
  try:z=await c.post(PATH,data=p);assert z.status_code==303,z.text
  finally:rr._KLIEN.post=original
  record('no-queue-native-before-dispatch',http=303)
  binary=os.environ['TERAFLOW_RUST_BIN'];await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release72-reader')
  try:
   await rr.mulai();assert not rr._KEMAMPUAN.get('first_bebas_once_save_v1');p=await payload(c);z=await post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-once-writer')is None,z.text
  finally:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
  record('actual72-sidecar-native-before-dispatch',safe=True)
  p=await payload(c,cara_timbang='DUA_KALI',nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis');z=await post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-once-writer')is None,z.text;id=ident(z.json())
  async with Session()as db:assert (await db.get(T,id)).status_tiket=='TERBUKA'
  q=await B.payload(c,id,berat_kg='1000');q={k:v for k,v in q.items()if k not in ('nomor_acuan','berat_acuan_kg')};z=await B.post(c,id,q);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust',z.text
  record('two-weigh-still-native-first-rust-second72',safe=True)

from contextlib import asynccontextmanager
@asynccontextmanager
async def fixture_server():
 import uvicorn
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
 while not server.started:await asyncio.sleep(.02)
 try:yield origin
 finally:server.should_exit=True;await task;sock.close()
async def browser_prepare(page,origin,mode):
 from playwright.async_api import expect
 await page.goto(origin+'/timbangan/pilih/BEBAS');await page.locator('a[href^="'+PATH+'"]').first.click()
 if mode=='react':await expect(page.locator('#root[data-first-family="jasa-timbang"]')).to_have_count(1)
 await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
 for d in await page.locator('form[data-simpan-luring] details').all():
  if not await d.get_attribute('open'):await d.locator('summary').first.click()
 await page.locator('[name="cara_timbang"][value="SEKALI"]').check()
 if mode=='react':await page.locator('#inbound-supplier').fill('Pemilik sintetis 1');await page.get_by_role('option',name='Pemilik sintetis 1').click()
 else:await page.locator('select[name="supplier_id"]').select_option('1')
 for name,value in [('berat_kg','5000'),('nama_sopir','Sopir sintetis'),('jumlah_karung','100'),('tara_lain_kg','1.2345')]:await page.locator('[name="'+name+'"]').fill(value)
 assert await page.locator('[name="nomor_polisi"]').input_value()==''
 return await page.locator('[name="kunci"]').input_value()
async def browser_flow():
 from playwright.async_api import async_playwright,expect
 from app.timbangan import format as fmt
 profiles=[]
 async with fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for mode,width in ([('react',390),('react',1280)]if os.getenv('SAVE_PHASE')=='visibility'else[('native',390),('react',390),('native',1280),('react',1280)]):
     os.environ['TERAFLOW_REACT_JASA_TIMBANG']='1'if mode=='react'else'0';ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda q:q.abort());await ctx.route('https://fonts.gstatic.com/**',lambda q:q.abort());page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     try:
      key=await browser_prepare(page,origin,mode);await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-once-form.png'),full_page=True)
      async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
      response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-once-writer')=='laravel-rust',(response.status,await response.text());answer=await response.json();id=ident(answer);await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await expect(page.locator('#pembuka')).not_to_be_visible();snap=await state(id)
      await expect(page.locator('body')).to_contain_text(fmt.kg(float(snap['berat_barang_kg'])));await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-once-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);await page.goto(origin+'/timbangan/tiket');await expect(page.locator(f'a[href="/timbangan/tiket/{id}"]')).to_have_count(0)
      async with Session()as db:assert(await db.get(T,id)).kunci_kiriman==key
      assert not errors,errors;profiles.append({'mode':mode,'width':width,'once_rust':True,'one_history_ticket':True,'one_audit':True,'no_second_measure':True})
     except Exception:
      await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content());raise
     finally:await ctx.close()
    if C==41 and os.getenv('SAVE_PHASE')!='visibility':
     os.environ['TERAFLOW_REACT_JASA_TIMBANG']='0';ctx=await browser.new_context(viewport={'width':390,'height':844},java_script_enabled=False);await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);page=await ctx.new_page()
     try:
      await page.goto(origin+PATH+'?mode=native');await page.locator('[name="cara_timbang"][value="SEKALI"]').check();await page.locator('select[name="supplier_id"]').select_option('1')
      for name,value in [('berat_kg','5000'),('nama_sopir','Sopir sintetis'),('jumlah_karung','100')]:await page.locator('[name="'+name+'"]').fill(value)
      async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
      response=await pending.value;assert response.status==303 and response.headers.get('x-teraflow-once-writer')is None;await page.wait_for_url('**/timbangan/transaksi/**');id=int(page.url.split('?')[0].rsplit('/',1)[1]);await state(id);record('once-no-js-native-browser',width=390,one_ticket_audit=True)
     finally:await ctx.close()
   finally:await browser.close()
 record('once-react-detail-visible-after-splash'if os.getenv('SAVE_PHASE')=='visibility'else'once-browser-entry-to-detail-history',profiles=profiles,physical_scale=False)
async def ack_browser():
 from playwright.async_api import async_playwright,expect
 os.environ['TERAFLOW_REACT_JASA_TIMBANG']='1'
 async with fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);page=await ctx.new_page();original=rr._KLIEN.post
   try:
    key=await browser_prepare(page,origin,'react');doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]=='/api/v1/jasa-timbang/simpan-sekali':assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic once browser ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    response=await pending.value;assert response.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();rows=await page.evaluate('window.timbanganLuring.antrean()');assert len(rows)==1 and rows[0]['kunci']==key and rows[0]['status']!='terkirim';before=await counts();assert await page.evaluate('window.__fixtureDocument')==doc;await page.screenshot(path=str(OUT/'once-ack-pending.png'),full_page=True)
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    response=await pending.value;assert response.status==200;answer=await response.json();id=ident(answer);assert answer['kunci']==key and await counts()==before;await state(id);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await expect(page.locator('#pembuka')).not_to_be_visible();await page.screenshot(path=str(OUT/'once-ack-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);record('once-browser-ack-loss-manual-sync',width=390,initial_http=503,retry_http=200,same_key=True,one_number_ticket_audit=True)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()


async def old_queue_cutover():
 import uvicorn,shutil
 from playwright.async_api import async_playwright,expect
 shutil.copytree(ROOT/'frontend/dist',ROOT/'tools/native72/frontend/dist',dirs_exist_ok=True)
 async def candidate_build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 for mode,width in [('native',390),('react',1280)]:
  os.environ['TERAFLOW_REACT_JASA_TIMBANG']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'cutover-old72-{mode}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_once_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release72-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='831429887bf5c1c9085f47de0a1f0ccb9a28cbdd';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old72 fixture did not start')
   if mode=='native':
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as new,httpx.AsyncClient(base_url=origin,trust_env=False)as legacy:
     for c in [new,legacy]:c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
     data=await payload(new);before=await counts();z=await asyncio.gather(post(new,data),post(legacy,data));assert all(q.status_code==200 and q.json()==z[0].json()for q in z),[(q.status_code,q.text)for q in z];await state(ident(z[0].json()));after=await counts();assert all(after[k]==before[k]+1 for k in ['timbangan_transaksi','timbangan_audit','timbangan_muatan','proses_terpadu','timbangan_kiriman']);record('mixed-exact72-native-new-rust-parallel-same-key',same_answer=True,one_number_ticket_audit=True)
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda q:q.abort());await ctx.route('https://fonts.gstatic.com/**',lambda q:q.abort());page=await ctx.new_page()
    try:
     key=await browser_prepare(page,origin,mode);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();protected=await outside();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type="submit"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as probe:assert(await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-once-writer')=='laravel-rust',(response.status,await response.text());answer=await response.json();assert answer['kunci']==key;id=ident(answer);await state(id);await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await outside()==protected;after=await counts();assert all(after[k]==before[k]+1 for k in ['timbangan_transaksi','timbangan_audit','timbangan_muatan','proses_terpadu','timbangan_kiriman'])
     await page.screenshot(path=str(OUT/f'cutover-{mode}-{width}-same-tab-confirmed.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await expect(page.locator('#pembuka')).not_to_be_visible();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);record('exact72-once-offline-same-tab-cutover',old_commit='831429887bf5c1c9085f47de0a1f0ccb9a28cbdd',mode=mode,width=width,old_source_binary_bundle=True,same_origin_document_key=True,one_number_ticket_audit=True,history_one=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()


async def extra_boundaries():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
  # Honor historical high codes without reusing their sequence or changing the Native allocator.
  prefix=f'BBS-{B.sekarang():%Y%m%d}-P1-'
  async with Session()as db:
   a=await db.get(B.TimbanganAkun,101);await B.service.simpan_timbang_pertama(db,akun=a,data=B.service.InputTimbang(kode=prefix+'099',kunci=str(uuid.uuid4()),arah='BEBAS',jenis_kode='BEBAS',cara_timbang='SEKALI',berat_kg=1000,supplier_id=1,nama_sopir='Sopir sintetis',muatan=[B.service.InputMuatan(jenis_kode='BEBAS',jumlah_karung=10)]))
  p=await payload(c);z=await post(c,p);assert z.status_code==200,z.text
  async with Session()as db:assert(await db.get(T,ident(z.json()))).kode==prefix+'100'
  record('counter-behind-historical-number-repaired',issued_suffix=100,no_number_reuse=True)
  for label,sql,restore in [('driver',"UPDATE timbangan_sopir SET nama='Sopir berubah' WHERE id=910","UPDATE timbangan_sopir SET nama='Sopir sintetis' WHERE id=910"),('alias',"INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) SELECT kunci_nama,nama,id FROM timbangan_sopir WHERE id=910","DELETE FROM timbangan_sopir_alias"),('config',"INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_jembatan_kg','9000')","DELETE FROM timbangan_config WHERE kunci='kapasitas_jembatan_kg'")]:
   p=await payload(c);before=await counts();original=rr._KLIEN.post
   async def stale(*args,**kw):
    if args[0]=='/api/v1/jasa-timbang/simpan-sekali':
     async with Session()as db:await db.execute(text(sql));await db.commit()
    return await original(*args,**kw)
   rr._KLIEN.post=stale
   try:z=await post(c,p);assert z.status_code==409 and await counts()==before,(label,z.status_code,z.text)
   finally:
    rr._KLIEN.post=original
    async with Session()as db:await db.execute(text(restore));await db.commit()
   record('stale-driver-alias-config',kind=label,http=409,no_insert_or_number=True)
  p=await payload(c);before=await counts();original=rr._KLIEN.post
  async def stale_day(*args,**kw):
   if args[0]=='/api/v1/jasa-timbang/simpan-sekali':
    plan=json.loads(kw['json']['payload']);plan['series']['date']=(B.sekarang()-timedelta(days=1)).date().isoformat();wire=json.dumps(plan,separators=(',',':'),allow_nan=False);kw['json']={'payload':wire}
    from app.timbangan.jasa_timbang.write.writer import proof
    kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(wire.encode()).hexdigest()})
   return await original(*args,**kw)
  rr._KLIEN.post=stale_day
  try:z=await post(c,p);assert z.status_code==409 and await counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('numbering-day-changed-before-commit',http=409,no_insert_or_number=True)
  p=await payload(c);z=await c.post(PATH,data=p);assert z.status_code==303,z.text
  async with Session()as db:t=await db.scalar(select(T).where(T.kunci_kiriman==p['kunci']));id=t.id;assert await db.get(K,p['kunci'])is None
  original=rr._KLIEN.post
  async def forbidden(*args,**kw):
   if args[0]=='/api/v1/jasa-timbang/simpan-sekali':raise AssertionError('legacy key must use Native comparator before dispatch')
   return await original(*args,**kw)
  rr._KLIEN.post=forbidden
  try:z=await post(c,p);assert z.status_code==200 and ident(z.json())==id,z.text
  finally:rr._KLIEN.post=original
  await state(id);record('legacy-nonqueued-ticket-key-replayed-through-queue',same_ticket_audit=True)
  p=await payload(c,nama_sopir='Sopir baru sintetis');original=rr._KLIEN.post;rr._KLIEN.post=forbidden
  try:z=await post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-once-writer')is None,z.text
  finally:rr._KLIEN.post=original
  record('new-driver-remains-native-before-post',safe=True)
  flags=['TERAFLOW_RUST_SIMPAN_KEDUA','TERAFLOW_RUST_SIMPAN_SEMENTARA','TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA','TERAFLOW_RUST_SIMPAN_KEDUA_JASA','TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS','TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS']
  for n in flags:os.environ[n]='0'
  try:p=await payload(c);z=await post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-once-writer')=='laravel-rust',z.text
  finally:
   for n in flags:os.environ[n]='1'
  record('only-once-mode-enabled',independent=True)


async def two_forms_replay():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1));a,b=await payload(c),await payload(c);b['waktu']=a['waktu'];assert a['kunci']!=b['kunci']and {k:v for k,v in a.items()if k!='kunci'}=={k:v for k,v in b.items()if k!='kunci'};before=await counts();zs=await asyncio.gather(post(c,a),post(c,b));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];ids=[ident(z.json())for z in zs];assert ids[0]!=ids[1]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(codes))==2;after=await counts();assert all(after[k]==before[k]+2 for k in ['timbangan_transaksi','timbangan_audit','timbangan_muatan','proses_terpadu','timbangan_kiriman'])
  retries=await asyncio.gather(post(c,a),post(c,b));assert all(z.status_code==200 and z.json()==old.json()for z,old in zip(retries,zs))and await counts()==after
  for id in ids:await state(id)
  record('two-independent-forms-before-save-identical-details-retry-own-ticket',official_numbers=codes,unique_tickets=2,original_intent_replays_to_own_ticket=True,no_third_ticket=True)


async def mixed_plain_boundary():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1));p=await payload(c);before=await counts();original=rr._KLIEN.post;inserted=False
  async def native_wins(*args,**kw):
   nonlocal inserted
   if args[0]=='/api/v1/jasa-timbang/simpan-sekali'and not inserted:
    inserted=True;z=await c.post(PATH,data=p);assert z.status_code==303,z.text
    from app.timbangan.jasa_timbang.write.writer import proof
    plan=json.loads(kw['json']['payload']);kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
   return await original(*args,**kw)
  rr._KLIEN.post=native_wins
  try:z=await post(c,p);assert z.status_code==409,z.text
  finally:rr._KLIEN.post=original
  after=await counts();assert all(after[k]==before[k]+1 for k in ['timbangan_transaksi','timbangan_audit','timbangan_muatan','proses_terpadu'])and after['timbangan_kiriman']==before['timbangan_kiriman']
  retry=await post(c,p);assert retry.status_code==200,retry.text;await state(ident(retry.json()));final=await counts();assert all(final[k]==after[k]for k in ['timbangan_transaksi','timbangan_audit','timbangan_muatan','proses_terpadu','number'])and final['timbangan_kiriman']==after['timbangan_kiriman']+1
  record('plain-native-commits-after-rust-preflight',rust_http=409,same_key_retry_http=200,receipt_reservation_rolled_back=True,one_number_ticket_audit=True,no_ambiguous_fallback=True)
  from app.timbangan.sopir import normalisasi_nama
  async with Session()as db:await db.execute(text('INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) VALUES(:k,:n,910)'),{'k':normalisasi_nama('Alias sintetis')[1],'n':'Alias sintetis'});await db.commit()
  p=await payload(c,nama_sopir='Alias sintetis');original=rr._KLIEN.post
  async def forbidden(*args,**kw):
   if args[0]=='/api/v1/jasa-timbang/simpan-sekali':raise AssertionError('alias stays Native before dispatch')
   return await original(*args,**kw)
  rr._KLIEN.post=forbidden
  try:z=await post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-once-writer')is None,z.text
  finally:rr._KLIEN.post=original
  await state(ident(z.json()));record('driver-alias-remains-native-before-dispatch',canonical_stored_name=True)

async def main():
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_bebas_once_save_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase in ('browser','visibility'):await browser_flow()
  elif phase=='ack':await ack_browser()
  elif phase=='recovery':await ack_browser();await old_queue_cutover()
  elif phase=='extra':await extra_boundaries()
  elif phase=='intents':await two_forms_replay()
  elif phase=='mixed-plain':await mixed_plain_boundary()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps({'outcome':'PASS','company':C,'cases':results,'production':False,'physical_scale':False},indent=2))
 finally:await rr.tutup();await engine.dispose()
if __name__=='__main__':asyncio.run(main())
