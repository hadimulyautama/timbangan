"""Synthetic single-row queued Partai append, using real Native HTTP entry points."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
import entry as B
from contextlib import asynccontextmanager
ROOT,OUT,C=B.ROOT,B.OUT,B.C
Session,rr,T=B.Session,B.rr,B.TimbanganTransaksi
FLAG='TERAFLOW_RUST_PARTAI_TAMBAH';ENDPOINT='/api/v1/partai/tambah-sementara';results=[]
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
def auth(c):c.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(11,versi=1))
def headers(p,**extra):return {'x-timbangan-kiriman':p['kunci'],'x-timbangan-akun':'101',**extra}
async def ticket(c,**change):
 p={'kunci':str(uuid.uuid4()),'supplier_id':'1','berat_kg':'12,345','jumlah_karung':'','aksi':'sementara',**change}
 z=await c.post('/timbangan/partai/GABAH_BASAH/baru',data=p,headers=headers(p,**{'x-timbangan-waktu':(B.sekarang()-timedelta(minutes=10)).isoformat()}));assert z.status_code==200,z.text
 return int(z.json()['tujuan'].split('?')[0].rsplit('/',1)[1])
async def payload(c,id,**opts):
 z=await c.get(f'/timbangan/partai/{id}?mode=native');assert z.status_code==200,z.text[:200]
 key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',z.text).group(1)
 return {'kunci':key,'berat_kg':'70','jumlah_karung':'','aksi':'sementara',**opts}
async def post(c,id,p,**h):return await c.post(f'/timbangan/partai/{id}',data=p,headers=headers(p,**h))
async def counts():
 async with Session() as db:return {n:await db.scalar(text('SELECT count(*) FROM '+n)) for n in ['timbangan_transaksi','timbangan_penimbangan','timbangan_audit','timbangan_muatan','proses_terpadu','timbangan_kiriman']}
async def state(id):
 async with Session() as db:
  t=await db.get(T,id);data={c.name:str(getattr(t,c.name)) for c in T.__table__.columns if c.name not in ['id','kode','kunci_kiriman','created_at','updated_at','timbang1_waktu_sistem','dikirim_pada']}
  data['cargo']=[{c.name:str(getattr(m,c.name)) for c in m.__table__.columns if c.name not in ['id','transaksi_id']} for m in t.muatan]
  data['steps']=[{c.name:str(getattr(s,c.name)) for c in s.__table__.columns if c.name not in ['id','transaksi_id','kunci_baris','waktu_sistem']} for s in t.penimbangan]
  data['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah)) for a in (await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.aksi=='TAMBAH_PENIMBANGAN',B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
  data['process']=(await B.snapshot(id))['process'];return data
async def outside():
 d=await B.untouched_tables();d.pop('timbangan_penimbangan')
 async with Session() as db:d['timbangan_pemeriksaan']=list((await db.execute(text("SELECT count(*),md5(coalesce(string_agg(md5(row_to_json(x)::text),'' ORDER BY md5(row_to_json(x)::text)),'')) FROM timbangan_pemeriksaan x"))).one())
 return d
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
@asynccontextmanager
async def fixture_server():
 import uvicorn
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
 while not server.started:await asyncio.sleep(.02)
 try:yield origin
 finally:server.should_exit=True;await task;sock.close()
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
  auth(c);stamp=(B.sekarang()-timedelta(minutes=5)).isoformat()
  # Same first physical timestamp is required for exact cross-ticket parity.
  for opts in [{},{'berat_kg':'0,0005'},{'berat_kg':'123,4567','jumlah_karung':'3'},{'berat_kg':'70','jumlah_karung':'0'}]:
   a,b=await ticket(c),await ticket(c)
   async with Session() as db:
    x,y=await db.get(T,a),await db.get(T,b);y.timbang1_waktu=x.timbang1_waktu;y.penimbangan[0].waktu=x.penimbangan[0].waktu;await db.commit()
   p,q=await payload(c,a,**opts),await payload(c,b,**opts)
   os.environ[FLAG]='0';x=await post(c,a,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,b,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-writer')=='laravel-rust',(x.text,y.status_code,y.text)
   left,right=await state(a),await state(b);assert left==right,(opts,left,right);record('native-rust-partai-append-parity',input=opts,exact_snapshot_equal=True,one_append_audit=True)
  id=await ticket(c)
  for opts in [{'berat_kg':'0'},{'berat_kg':'-1'},{'berat_kg':'1000001'},{'berat_kg':'nan'},{'jumlah_karung':'1,5'},{'jumlah_karung':'-1'}]:
   p=await payload(c,id,**opts);before=await counts();old=await state(id);z=await post(c,id,p);assert z.status_code==422 and await counts()==before and await state(id)==old,(opts,z.status_code,z.text);record('invalid-input-atomic-no-write',input=opts,http=422)
  p=await payload(c,id,jumlah_karung='3');before=await counts();zs=await asyncio.gather(*(post(c,id,p) for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json() for z in zs),[(z.status_code,z.text)for z in zs];after=await counts();assert after['timbangan_penimbangan']==before['timbangan_penimbangan']+1 and after['timbangan_audit']==before['timbangan_audit']+1 and after['timbangan_transaksi']==before['timbangan_transaksi'];assert (await post(c,id,{**p,'berat_kg':'71'})).status_code==409 and await counts()==after
  os.environ[FLAG]='0';z=await post(c,id,p);os.environ[FLAG]='1';assert z.status_code==200 and z.json()==zs[0].json() and await counts()==after
  f=ROOT/'tools'/f'partai-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=zs[0].json())))
  try:
   proc=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_append_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release73-reader')});assert await proc.wait()==0
  finally:f.unlink(missing_ok=True)
  assert await counts()==after;record('parallel-identical-conflict-flag-old73-replay',parallel=4,one_ticket_one_append_audit=True)
  a,b=await payload(c,id),await payload(c,id);assert a['kunci']!=b['kunci'];before=await counts();zs=await asyncio.gather(post(c,id,a),post(c,id,b))
  for p,z in zip([a,b],zs):
   if z.status_code==409:z=await post(c,id,p)
   assert z.status_code==200,z.text
  after=await counts();assert after['timbangan_penimbangan']==before['timbangan_penimbangan']+2 and after['timbangan_audit']==before['timbangan_audit']+2 and after['timbangan_transaksi']==before['timbangan_transaksi']
  assert all(z.status_code==200 for z in await asyncio.gather(post(c,id,a),post(c,id,b))) and await counts()==after;record('two-new-intents-same-weight-retained-and-replay',one_ticket=True,two_rows_two_audits=True,stale_retry_same_key=True)
  p=await payload(c,id);original=rr._KLIEN.post
  async def lost(*args,**kw):
   z=await original(*args,**kw)
   if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK lost')
   return z
  rr._KLIEN.post=lost
  try:z=await post(c,id,p);assert z.status_code==503,z.text
  finally:rr._KLIEN.post=original
  before=await counts();z=await post(c,id,p);assert z.status_code==200 and await counts()==before;record('committed-ack-lost',initial_http=503,retry_http=200,no_duplicate=True)
  p=await payload(c,id,jumlah_karung='9');before=await counts();old=await state(id)
  async with Session() as db:
   await db.execute(text("CREATE FUNCTION fixture_fail_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='TAMBAH_PENIMBANGAN' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_audit()'));await db.commit()
  try:z=await post(c,id,p);assert z.status_code==503 and await counts()==before and await state(id)==old,z.text
  finally:
   async with Session() as db:await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_audit()'));await db.commit()
  assert (await post(c,id,p)).status_code==200;record('rollback-row-total-cargo-audit-process-receipt',same_key_retry=True)
  for label,sql,restore,expected in [('ticket',f'UPDATE timbangan_transaksi SET terkunci=true WHERE id={id}',f'UPDATE timbangan_transaksi SET terkunci=false WHERE id={id}',409),('config',"INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_timbangan_kecil_kg','100')","DELETE FROM timbangan_config WHERE kunci='kapasitas_timbangan_kecil_kg'",409),('access',f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'",403)]:
   p=await payload(c,id);before=await counts();original=rr._KLIEN.post
   async def stale(*args,**kw):
    if args[0]==ENDPOINT:
     async with Session() as db:await db.execute(text(sql));await db.commit()
    return await original(*args,**kw)
   rr._KLIEN.post=stale
   try:z=await post(c,id,p);assert z.status_code==expected and await counts()==before,(label,z.status_code,z.text)
   finally:
    rr._KLIEN.post=original
    async with Session() as db:await db.execute(text(restore));await db.commit()
   record('stale-snapshot-or-access-no-write',kind=label,http=expected)
  p=await payload(c,id);original=rr._KLIEN.post;before=await counts()
  async def foreign(*args,**kw):
   if args[0]==ENDPOINT:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((4-len(raw)%4)%4)));claim['company_id']=C+1;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,id,p);assert z.status_code==403 and await counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('foreign-company-signed-envelope-rejected',http=403)
  p=await payload(c,id);before=await counts();old=await outside();z=await post(c,id,p);assert z.status_code==200 and await outside()==old;record('populated-padiflow-stock-orders-receipts-unchanged',outside_tables=len(old),no_number_allocation=True)
  p=await payload(c,id);z=await c.post(f'/timbangan/partai/{id}',data=p);assert z.status_code==303 and z.headers.get('x-teraflow-partai-writer') is None
  before=await counts();z=await post(c,id,p);assert z.status_code==200,z.text
  assert (await counts())['timbangan_penimbangan']==before['timbangan_penimbangan'];record('legacy-plain-row-key-replay-remains-native',one_append_audit=True)
  p=await payload(c,id);before=await counts();original=rr._KLIEN.post;inserted=False
  async def native_wins(*args,**kw):
   nonlocal inserted
   if args[0]==ENDPOINT and not inserted:
    inserted=True;z=await c.post(f'/timbangan/partai/{id}',data=p);assert z.status_code==303,z.text
    from app.timbangan.partai_form.write.writer import proof
    plan=json.loads(kw['json']['payload']);kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
   return await original(*args,**kw)
  rr._KLIEN.post=native_wins
  try:z=await post(c,id,p);assert z.status_code==409,z.text
  finally:rr._KLIEN.post=original
  after=await counts();assert after['timbangan_penimbangan']==before['timbangan_penimbangan']+1 and after['timbangan_audit']==before['timbangan_audit']+1 and after['timbangan_kiriman']==before['timbangan_kiriman']
  z=await post(c,id,p);assert z.status_code==200;last=await counts();assert last['timbangan_penimbangan']==after['timbangan_penimbangan'] and last['timbangan_audit']==after['timbangan_audit'];record('plain-native-commits-after-preflight',rust_http=409,same_key_retry_http=200,one_append_audit=True)
  p=await payload(c,id,berat_kg=['10','11']);before=await counts();z=await post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-writer') is None and (await counts())['timbangan_penimbangan']==before['timbangan_penimbangan']+2;record('multi-row-stays-native',rows=2)
  # Native create/finalize boundaries are exercised, no shared contract patch.
  other=await ticket(c);p=await payload(c,other,berat_kg='',jumlah_karung='1',aksi='selesai');z=await post(c,other,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-writer') is None
  async with Session() as db:assert (await db.get(T,other)).status_tiket=='SELESAI'
  record('create-and-finish-stay-native',closed=True)
async def browser_prepare(page,origin,id):
 from playwright.async_api import expect
 await page.goto(origin+'/timbangan/tiket?tab=partai');await page.locator(f'a[href="/timbangan/partai/{id}"],a[href^="/timbangan/partai/{id}?"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
 await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if os.environ.get('TERAFLOW_REACT_PARTAI_FORM')=='1' else 0);await page.locator('[name="berat_kg"]').fill('70');await page.locator('[name="jumlah_karung"]').fill('3');return await page.locator('[name="kunci"]').input_value()
async def browser_flow():
 from playwright.async_api import async_playwright,expect
 from app.timbangan import format as fmt
 profiles=[]
 async with fixture_server() as origin,httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
  auth(c)
  async with async_playwright() as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
     os.environ['TERAFLOW_REACT_PARTAI_FORM']='1' if mode=='react' else '0';id=await ticket(c);before=await counts();ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda q:q.abort());await ctx.route('https://fonts.gstatic.com/**',lambda q:q.abort());page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     try:
      key=await browser_prepare(page,origin,id);await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-partai-form.png'),full_page=True)
      async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.locator('button[value="sementara"]').click()
      z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-partai-writer')=='laravel-rust',(z.status,await z.text());assert (await z.json())['kunci']==key;await page.wait_for_url('**/timbangan/partai/'+str(id)+'?ok=*');await expect(page.locator('#pembuka')).not_to_be_visible();snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1 and snap['status_tiket']=='TERBUKA';await expect(page.locator('body')).to_contain_text(fmt.angka_rinci(float(snap['timbang1_kg']))+' kg');after=await counts();assert after['timbangan_transaksi']==before['timbangan_transaksi'] and after['timbangan_audit']==before['timbangan_audit']+1
      await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-partai-saved.png'),full_page=True);await page.get_by_role('link',name='Detail tiket',exact=True).click();await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible();await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-partai-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi?tab=partai');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);assert not errors,errors;profiles.append(dict(mode=mode,width=width,one_ticket_one_append_audit=True,key_preserved=True))
     except Exception:
      await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content());raise
     finally:await ctx.close()
    if C==41:
     os.environ['TERAFLOW_REACT_PARTAI_FORM']='0';id=await ticket(c);ctx=await browser.new_context(viewport={'width':390,'height':844},java_script_enabled=False);await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);page=await ctx.new_page()
     try:
      await page.goto(origin+f'/timbangan/partai/{id}?mode=native');await page.locator('[name="berat_kg"]').fill('70');await page.locator('[name="jumlah_karung"]').fill('3')
      async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.locator('button[value="sementara"]').click()
      z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-partai-writer') is None;await page.wait_for_url('**/timbangan/partai/'+str(id)+'?ok=*');snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1;record('partai-no-js-native-browser',width=390,one_append_audit=True)
     finally:await ctx.close()
   finally:await browser.close()
 record('partai-operator-active-save-detail-history',profiles=profiles,physical_scale=False)
async def recovery():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'
 async with fixture_server() as origin,httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
  auth(c);id=await ticket(c)
  async with async_playwright() as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);page=await ctx.new_page();original=rr._KLIEN.post
   try:
    key=await browser_prepare(page,origin,id);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK loss')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.locator('button[value="sementara"]').click()
    z=await pending.value;assert z.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();before=await counts();assert await page.evaluate('window.__fixtureDocument')==doc
    q=await page.evaluate('window.timbanganLuring.antrean()');assert len(q)==1 and q[0]['kunci']==key;await page.screenshot(path=str(OUT/'partai-ack-pending.png'),full_page=True)
    async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    z=await pending.value;assert z.status==200 and (await z.json())['kunci']==key and await counts()==before;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/partai/'+str(id)+'?ok=*');await expect(page.locator('#pembuka')).not_to_be_visible();snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1;await page.screenshot(path=str(OUT/'partai-ack-confirmed.png'),full_page=True);record('partai-mobile-ack-loss-manual-sync',width=390,initial_http=503,retry_http=200,same_key=True,one_append_audit=True)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()
 async def candidate_build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 for mode,width in [('native',390),('react',1280)]:
  os.environ['TERAFLOW_REACT_PARTAI_FORM']='1' if mode=='react' else '0'
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:auth(c);id=await ticket(c)
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'cutover-old73-{mode}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_append_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release73-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='a0c6db5c0a4b825da8eb470b5c2e7415cf30ef9d';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old73 server did not start')
   async with async_playwright() as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda q:q.abort());await ctx.route('https://fonts.gstatic.com/**',lambda q:q.abort());page=await ctx.new_page()
    try:
     key=await browser_prepare(page,origin,id);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();protected=await outside();await ctx.set_offline(True);await page.locator('button[value="sementara"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False) as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-partai-writer')=='laravel-rust',(z.status,await z.text());assert (await z.json())['kunci']==key;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await outside()==protected
     after=await counts();assert after['timbangan_transaksi']==before['timbangan_transaksi'] and after['timbangan_penimbangan']==before['timbangan_penimbangan']+1 and after['timbangan_audit']==before['timbangan_audit']+1
     snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1;await page.screenshot(path=str(OUT/f'cutover-{mode}-{width}-same-tab-confirmed.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/partai/'+str(id)+'?ok=*');record('exact73-partai-offline-same-tab-cutover',old_commit='a0c6db5c0a4b825da8eb470b5c2e7415cf30ef9d',mode=mode,width=width,old_source_local_binary_bundle=True,same_origin_document_key=True,one_ticket_one_append_audit=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()

async def exact_binary_smoke():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
  auth(c);id=await ticket(c);p=await payload(c,id,jumlah_karung='3');before=await counts();old=await outside();z=await post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-writer')=='laravel-rust',z.text
  saved=await counts();snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1 and snap['status_tiket']=='TERBUKA';assert saved['timbangan_transaksi']==before['timbangan_transaksi'] and await outside()==old
  retry=await post(c,id,p);assert retry.status_code==200 and retry.json()==z.json() and await counts()==saved;record('final-comment-aligned-binary-real-http-append-replay',one_ticket_one_append_audit=True,outside_tables=len(old))

async def main():
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('partai_append_save_v1') is True
  if os.getenv('SAVE_PHASE')=='exact':await exact_binary_smoke()
  elif os.getenv('SAVE_PHASE')=='browser':await browser_flow()
  elif os.getenv('SAVE_PHASE')=='recovery':await recovery()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
