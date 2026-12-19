"""Synthetic-only unlinked supplier Return first/draft/final unit."""
from transfer_entry import *
import driver_identity_entry as D
import transfer_entry as TR
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
FLAG='TERAFLOW_RUST_RETUR_KELUAR';PATH='/timbangan/timbang/RETUR_SUPPLIER';FIRST='/api/v1/retur-keluar/simpan-pertama';SECOND='/api/v1/timbang-kedua/simpan';results=[]
counts=D.counts
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def payload(c,driver='new',vehicle='new',target=None,**opts):
 name=D.newname()if driver=='new'else D.ALIAS if driver=='alias'else'Sopir sintetis'
 p=await X.payload(c,'RETUR_SUPPLIER');p.update(berat_kg='5000',nama_sopir=name,nomor_polisi=D.N.plate()if vehicle=='new'else'W 123 UJ',berat_acuan_kg='10000',tara_lain_kg='7.125',tara_per_karung_kg='0.3333');p.update(opts);return p
async def post(c,p,**h):return await c.post(PATH,data=p,headers=A.headers(p,**h))
async def second_payload(c,id,temporary=False,**opts):
 return await B.payload(c,id,aksi='sementara'if temporary else'selesai',berat_kg='14900'if temporary else'15000',jumlah_karung='200',tara_per_karung_kg='12.5',berat_acuan_kg='10000',nomor_acuan='',waktu=X.STAMP,**opts)
async def send(c,p,id=None,native=False,parallel=1):
 os.environ[FLAG]='0'if native else'1'
 try:zs=await asyncio.gather(*((post(c,p)if id is None else B.post(c,id,p))for _ in range(parallel)))
 finally:os.environ[FLAG]='1'
 header='x-teraflow-return-outgoing-first-writer'if id is None else'x-teraflow-return-outgoing-'+('draft'if p['aksi']=='sementara'else'second')+'-writer'
 assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs]
 assert(zs[0].headers.get(header)=='laravel-rust')is(not native),(header,zs[0].headers)
 return zs[0]
async def state(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None);raw=await V.raw(id);t=raw['ticket'];md=d['process']['metadata_domain']
 assert t['arah']=='RETUR_KELUAR'and t['jenis_kode']=='RETUR_SUPPLIER'and t['supplier_id']in(1,2)and t['pelanggan_id']is None and not t['jasa']and t['pengiriman_pk_id']is None
 assert float(t['tara_lain_kg'])==0 and all(float(c['tara_per_karung_kg'])==0 for c in raw['cargo'])
 assert md['nama_sopir']==t['nama_sopir']and md['kendaraan_id']==t['kendaraan_id']and d['process']['jenis_pemilik']=='pabrik'and d['process']['id_pemilik']is None
 d['nama_sopir']=md['nama_sopir']='canonical-driver'
 for k in ['nomor_polisi','kendaraan_id']:d[k]=md[k]='canonical-'+k
 d['audits']=[dict(aksi=a['aksi'],ringkasan=a['ringkasan'].replace(t['nomor_polisi'],'canonical-plate'),sesudah=json.loads(a['nilai_sesudah'])if a['nilai_sesudah']else None)for a in raw['audits']]
 return d
async def rollback(id,path,p,answer):
 f=ROOT/'tools'/f'return-replay-{C}.json';f.write_text(json.dumps(dict(id=id,path=path,payload=p,answer=answer)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/return_outgoing_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release94-reader')});assert await child.wait()==0
 finally:f.unlink(missing_ok=True)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for driver in ['stored','new','alias']:
   for vehicle in ['stored','new']:
    target=None
    p,q=await payload(c,driver,vehicle,target),await payload(c,driver,vehicle,target);q['waktu']=p['waktu'];n=await send(c,p,native=True);z=await send(c,q,parallel=4);a,b=P.ident(n.json()),P.ident(z.json());assert await state(a)==await state(b),(driver,vehicle);initial=(await V.raw(b))['ticket'];assert initial['nama_sopir']==(D.PRIMARY if driver=='alias'else q['nama_sopir']);receipts=[(PATH,q,z.json())]
    for tmp in [True,False]:
     left,right=await second_payload(c,a,tmp),await second_payload(c,b,tmp);await send(c,left,a,native=True);z=await send(c,right,b,parallel=4);assert await state(a)==await state(b),(driver,vehicle,tmp);receipts.append((f'/timbangan/tiket/{b}',right,z.json()))
    raw=await V.raw(b);t=raw['ticket'];assert len(raw['audits'])==3 and not raw['steps']and t['status_tiket']=='SELESAI'and float(t['netto_timbangan_kg'])==10000 and float(t['berat_barang_kg'])==10000 and float(t['total_tara_kg'])==0
    assert all(t[k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','lintasan_transfer','aturan_snapshot','kendaraan_id','nomor_polisi','nama_sopir'])
    before=await counts()
    for path,body,answer in receipts:
     z=await c.post(path,data=body,headers=A.headers(body));assert z.status_code==200 and z.json()==answer and await V.raw(b)==raw and await counts()==before,z.text
     assert(await c.post(path,data={**body,'catatan':'berubah sintetis'},headers=A.headers(body))).status_code==409
     await rollback(b,path,body,answer);assert await counts()==before and await V.raw(b)==raw
    record('supplier-return-whole-loop-native-parity-parallel-replay-rollback94',driver=driver,vehicle=vehicle,target=target,audits=3,receipts=3)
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
   record('supplier-return-retry-distinct-intents-owned-actors',mode=mode)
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
   before=await counts();z=await send(c,p,id);id=P.ident(z.json());assert await counts()==before;record('supplier-return-ACK-lost-canonical-retry',stage=stage)
  # Shared DAO changed only the ManualTransfer gate; other modes retain their identity units.
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   p=await D.payload(c,f,k);z=await D.post(c,f,k,p);assert z.status_code==200 and z.headers.get(D.F[f][1])=='laravel-rust',z.text;record('shared-first-identity-other-mode-regression',family=f)
  import once_identity_entry as O
  p=await O.payload(c);z=await O.post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-once-writer')=='laravel-rust';record('once92-identity-regression')
  assert await D.outside()==protected;record('unrelated-stock-orders-PF-receipts-aliases-unchanged',tables=len(protected))


async def source_ticket(c):
 p=await X.payload(c,'GABAH_KERING');z=await X.post(c,'GABAH_KERING',p);assert z.status_code==200,z.text
 id=P.ident(z.json());p=await B.payload(c,id,aksi='selesai',berat_kg='5000',waktu=X.STAMP);z=await B.post(c,id,p);assert z.status_code==200,z.text;return id
async def link_header(db,id,source,status='diajukan'):
 key=str(uuid.uuid4())
 return await db.scalar(text("INSERT INTO retur_supplier(kode,penerimaan_tiket_id,supplier_id,timbangan_transaksi_id,status,alasan,sumber,kunci,sidik,input_by,waktu) VALUES(:code,:source,1,:id,:status,'Fixture sintetis','{}'::json,:key,repeat('a',64),1,now()) RETURNING id"),{'code':'RS-FIX-'+uuid.uuid4().hex[:20],'source':source,'id':id,'status':status,'key':key})

async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if not(C==41 and os.getenv('GATE_RESUME')):
   for stage in ['first','draft','final']:
    id=None if stage=='first'else P.ident((await send(c,await payload(c))).json())
    for gate in ['flag','capability','old94']:
     p=await payload(c)if id is None else await second_payload(c,id,stage=='draft');old=rr._KLIEN.post;caps=dict(rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN'];calls=[]
     if gate=='old94':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release94-reader');await rr.mulai();old=rr._KLIEN.post
     elif gate=='flag':os.environ[FLAG]='0'
     else:rr._KEMAMPUAN.pop('first_return_outgoing_v1'if id is None else'second_return_outgoing_draft_v1'if stage=='draft'else'second_return_outgoing_save_v1',None)
     async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
     rr._KLIEN.post=spy
     try:z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==200 and not calls,z.text
     finally:
      rr._KLIEN.post=old;rr._KEMAMPUAN=caps;os.environ[FLAG]='1'
      if gate=='old94':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
     record('three-stage-native-fallback-before-dispatch',stage=stage,gate=gate)
     if id is not None and stage=='final':id=P.ident((await send(c,await payload(c))).json())
   # The two PadiFlow tables remain read-only. A concurrent link wins under the same ticket lock.
   for stage in ['draft','final']:
    source=await source_ticket(c);id=P.ident((await send(c,await payload(c))).json());p=await second_payload(c,id,stage=='draft');before=await counts();snapshot=await V.raw(id)
    async with Session()as owner:
     await owner.execute(text('SELECT id FROM timbangan_transaksi WHERE id=:id FOR UPDATE'),{'id':id})
     pending=asyncio.create_task(B.post(c,id,p))
     try:
      # Observe the Rust row-lock wait, not a synthetic HTTP shortcut.
      for _ in range(100):
       async with Session()as db:waiting=await db.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE wait_event_type='Lock' AND query LIKE '%to_jsonb(t)%FOR UPDATE%')"))
       if waiting:break
       await asyncio.sleep(.01)
      else:raise AssertionError('Rust did not wait on canonical ticket lock')
      await link_header(owner,id,source);await owner.commit();z=await pending;assert z.status_code==409 and await counts()==before and await V.raw(id)==snapshot,z.text
      z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-return-outgoing-second-writer')is None and z.headers.get('x-teraflow-return-outgoing-draft-writer')is None,z.text
      raw=await V.raw(id);assert len(raw['audits'])==2 and raw['ticket']['status_tiket']==('TERBUKA'if stage=='draft'else'SELESAI')
     finally:
      if not pending.done():pending.cancel()
      async with Session()as db:await db.execute(text('DELETE FROM retur_supplier WHERE timbangan_transaksi_id=:id'),{'id':id});await db.commit()
    record('PF-link-concurrent-lock-stale409-same-intent-native-retry',stage=stage,stock_unchanged=True)
   for stage in ['first','draft','final']:
    id=None if stage=='first'else P.ident((await send(c,await payload(c))).json());p=await payload(c)if id is None else await second_payload(c,id,stage=='draft')
    for condition in ['company','access','snapshot']:
     old=rr._KLIEN.post;before=await counts();observed=[];numbers=await P.numbers()
     async def stale(*a,**kw):
      if a[0]==(FIRST if id is None else SECOND):
       if condition=='company':
        h=dict(kw['headers']);claim=json.loads(base64.urlsafe_b64decode(h['x-riwayat-proof']+'='*((-len(h['x-riwayat-proof']))%4)));claim['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');h['x-riwayat-proof']=raw;h['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=h
       else:
        sql=f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'"if condition=='access'else"UPDATE suppliers SET nama_supplier='Berubah sintetis' WHERE id=1"if id is None else f"UPDATE timbangan_transaksi SET terkunci=true WHERE id={id}"
        async with Session()as db:await db.execute(text(sql));await db.commit()
       observed.append(await counts())
      return await old(*a,**kw)
     rr._KLIEN.post=stale
     try:z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==(409 if condition=='snapshot'else 403)and observed and await counts()==observed[0]and await P.numbers()==numbers,(stage,condition,z.status_code,z.text)
     finally:
      rr._KLIEN.post=old
      async with Session()as db:
       await db.execute(text(f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'"));await db.execute(text("UPDATE suppliers SET nama_supplier='Pemasok sintetis' WHERE id=1"))
       if id:await db.execute(text('UPDATE timbangan_transaksi SET terkunci=false WHERE id=:id'),{'id':id})
       await db.commit()
     record('three-stage-company-access-snapshot-atomic',stage=stage,condition=condition)
   for stage in ['first','draft','final']:
    for table,event in ([('timbangan_muatan','INSERT'),('timbangan_audit','INSERT'),('proses_terpadu','INSERT'),('timbangan_kiriman','UPDATE')]if stage=='first'else[('timbangan_audit','INSERT'),('timbangan_kiriman','UPDATE')]+([('timbangan_pemeriksaan','INSERT')]if stage=='final'else[])):
     id=None if stage=='first'else P.ident((await send(c,await payload(c))).json());p=await payload(c)if id is None else await second_payload(c,id,stage=='draft')
     if table=='timbangan_pemeriksaan':p['berat_acuan_kg']='9900'
     before=await counts();numbers=await P.numbers();snapshot=await V.raw(id)if id else None
     async with Session()as db:await db.execute(text("CREATE FUNCTION fixture_return_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_return_fail BEFORE {event} ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_return_fail()'));await db.commit()
     try:z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==503 and await counts()==before and await P.numbers()==numbers,z.text
     finally:
      async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_return_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_return_fail()'));await db.commit()
     if id:assert await V.raw(id)==snapshot
     assert(await send(c,p,id)).status_code==200;record('three-stage-whole-unit-rollback',stage=stage,table=table)
   # Native parity when control opens an inspection, or a legacy page sends spare tare.
   for reference in ['9900','10200','10000.0005']:
    ids=[P.ident((await send(c,await payload(c),native=n)).json())for n in [True,False]]
    for tmp in [True,False]:
     ps=[await second_payload(c,id,tmp)for id in ids]
     for p in ps:p['berat_acuan_kg']=reference;p['tara_per_karung_kg']='999'
     await send(c,ps[0],ids[0],native=True);await send(c,ps[1],ids[1]);assert await state(ids[0])==await state(ids[1])
    snapshot=await B.snapshot(ids[1]);record('inspection-rounding-zero-tare-native-parity',reference=reference,checks=snapshot['checks'])
   # Two final intents race: one canonical final audit/inspection.
   id=P.ident((await send(c,await payload(c))).json());ps=[await second_payload(c,id)for _ in range(2)];ps[1]['berat_kg']='15001';zs=await asyncio.gather(*(B.post(c,id,p)for p in ps));assert sorted(z.status_code for z in zs)in([200,409],[200,422]);snap=await B.snapshot(id);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1;record('two-final-intents-one-ticket-final-audit',statuses=[z.status_code for z in zs])
   # Old/noqueue/custom/other-direction dispatch remains Native.
   old=rr._KLIEN.post;calls=[]
   async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
   rr._KLIEN.post=spy
   try:
    p=await payload(c);z=await c.post(PATH,data=p);assert z.status_code==303 and not calls
    for kind in ['RETUR_PELANGGAN']:
     p=await X.payload(c,kind);z=await X.post(c,kind,p);assert z.status_code==200 and z.headers.get('x-teraflow-return-incoming-first-writer')=='laravel-rust',z.text
    calls.clear()
    p=await payload(c)
    async with Session()as db:await db.execute(text("UPDATE timbangan_jenis SET ambang_nilai=3 WHERE kode='RETUR_SUPPLIER'"));await db.commit()
    try:z=await post(c,p);assert z.status_code==200 and not calls,z.text
    finally:
     async with Session()as db:await db.execute(text("UPDATE timbangan_jenis SET ambang_nilai=2 WHERE kode='RETUR_SUPPLIER'"));await db.commit()
   finally:rr._KLIEN.post=old
   record('noqueue-supplier-return-custom-rules-native')
  from starlette.responses import Response
  from app.timbangan.main import health
  for gate in ['ready','flag','capability']:
   caps=dict(rr._KEMAMPUAN)
   if gate=='flag':os.environ[FLAG]='0'
   elif gate=='capability':rr._KEMAMPUAN.pop('second_return_outgoing_save_v1',None)
   try:
    r=Response();h=await health(r);assert h['status']=='ok'and h['skema']['selaras']and r.headers['x-teraflow-return-outgoing-writer']==('laravel-rust-ready'if gate=='ready'else'native')and r.headers['x-teraflow-transfer-identity-writer']=='laravel-rust-ready';record('return-readiness-independent-existing',gate=gate)
   finally:os.environ[FLAG]='1';rr._KEMAMPUAN=caps

async def prepare(page,origin,target,plate,mode):
 from playwright.async_api import expect
 await page.goto(origin+'/timbangan/pilih/RETUR_KELUAR');link=page.locator('a[href="'+PATH+'"]');await expect(link).to_have_count(1);await link.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0)
 for d in await page.locator('form[data-simpan-luring] details').all():
  if not await d.get_attribute('open'):await d.locator('summary').first.click()
 if mode=='react':
  await page.locator('#inbound-supplier').fill('Pemasok sintetis');await page.get_by_role('option',name='Pemasok sintetis',exact=False).click()
 else:await page.locator('select[name="supplier_id"]').select_option('1')
 for name,value in [('berat_kg','5000'),('nomor_polisi',D.N.plate()if plate else'W 123 UJ'),('nama_sopir',D.ALIAS if target=='alias'else D.newname()),('jumlah_karung','200'),('berat_acuan_kg','10000'),('waktu',X.STAMP),('catatan','Catatan sintetis')]:
  field=page.locator('[name="'+name+'"]')
  if await field.count():await field.fill(value)
 return await page.locator('[name="kunci"]').input_value()
async def finish_ui(page,origin,id,mode):
 from playwright.async_api import expect
 await X.check_open(page,origin,id);await page.locator(f'a[href="/timbangan/tiket/{id}"]').click();initial=(await V.raw(id))['ticket']
 for temporary in [True,False]:
  await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
  for d in await page.locator('form[data-simpan-luring] details').all():
   if not await d.get_attribute('open'):await d.locator('summary').first.click()
  for name,value in [('berat_kg','14900'if temporary else'15000'),('jumlah_karung','200'),('berat_acuan_kg','10000'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
  key=await page.locator('[name="kunci"]').input_value()
  async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="'+('sementara'if temporary else'selesai')+'"]').click()
  z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-return-outgoing-'+('draft'if temporary else'second')+'-writer')=='laravel-rust'and P.ident(answer)==id
  await page.wait_for_url('**/timbangan/'+('tiket/'if temporary else'transaksi/')+str(id)+'?ok=*');raw=await V.raw(id);assert raw['ticket']['status_tiket']==('TERBUKA'if temporary else'SELESAI')and len(raw['audits'])==(2 if temporary else 3)
 raw=await V.raw(id);assert all(raw['ticket'][k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','aturan_snapshot','kendaraan_id','nama_sopir','pelanggan_id'])and float(raw['ticket']['netto_timbangan_kg'])==10000 and float(raw['ticket']['total_tara_kg'])==0
 await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)

async def browser():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for target in ['new','alias']:
     for mode,width,plate in [('native',390,True),('react',390,False),('native',1280,False),('react',1280,True)]:
      index+=1
      if index<=int(os.getenv('UI_SKIP','0')):continue
      os.environ['TERAFLOW_REACT_RETUR_KELUAR']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';ctx=await context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=target.replace(':','-')+'-'+mode+'-'+str(width)
      try:
       key=await prepare(page,origin,target,plate,mode);await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-return-outgoing-first-writer')=='laravel-rust';id=P.ident(answer);await finish_ui(page,origin,id,mode);await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True);assert not errors,errors;record('return-operator-selection-first-draft-finish-detail-history',target=target,mode=mode,width=width,plate=plate,same_ticket=id,audits=3)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:await ctx.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import socket,uvicorn
 async def build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 # Same loaded document, same origin, same queue/key: old #93 offline intent dispatched after replacement.
 for index,(target,mode,width,stage) in enumerate([(t,m,w,a)for t,m,w in [('new','native',390),('alias','react',1280)]for a in ['first','draft','final']]):
  if index<int(os.getenv('RECOVERY_SKIP','0')):continue
  os.environ['TERAFLOW_REACT_RETUR_KELUAR']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/('old94-'+mode+'-'+stage+'.log')).open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/return_outgoing_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release94-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='64f45d680379be3a27d259b1f70add329c02c028';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact94 server did not start')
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
      for name,value in [('berat_kg','14900'if stage=='draft'else'15000'),('jumlah_karung','200'),('berat_acuan_kg','10000'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
      key=await page.locator('[name="kunci"]').input_value();postpath=f'/timbangan/tiket/{id}';button=page.locator('button[value="'+('sementara'if stage=='draft'else'selesai')+'"]');initial=(await V.raw(id))['ticket']
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();await ctx.set_offline(True);await button.click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+postpath)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-return-outgoing-'+('first'if stage=='first'else'draft'if stage=='draft'else'second')+'-writer')=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc
     if stage=='first':await X.delta(before,await P.counts())
     else:
      raw=await V.raw(id);assert P.ident(answer)==id and len(raw['audits'])==2 and raw['ticket']['status_tiket']==('TERBUKA'if stage=='draft'else'SELESAI')and all(raw['ticket'][k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','lintasan_transfer','aturan_snapshot']);after=await P.counts();assert after['timbangan_transaksi']==before['timbangan_transaksi']and after['timbangan_audit']==before['timbangan_audit']+1 and after['timbangan_kiriman']==before['timbangan_kiriman']+1
     await page.screenshot(path=str(OUT/('cutover94-'+mode+'-'+stage+'.png')),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     if stage=='first':await finish_ui(page,origin,P.ident(answer),mode)
     else:await page.wait_for_url('**'+postpath+'?ok=*'if stage=='draft'else'**/timbangan/transaksi/'+str(id)+'?ok=*')
     record('return-exact94-queue-same-tab-cutover',mode=mode,width=width,stage=stage,same_origin_document_key=True)
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()
 # Mobile UI committed first-weigh ACK loss, then retry original queued item.
 os.environ['TERAFLOW_REACT_RETUR_KELUAR']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());old=rr._KLIEN.post
   try:
    key=await prepare(page,origin,'alias',True,'react');before=await P.counts()
    async def lost(*args,**kw):
     z=await old(*args,**kw)
     if args[0]==FIRST:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic mobile Transfer ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    assert(await pending.value).status==503;rr._KLIEN.post=old;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await X.delta(before,await P.counts());counts=await P.counts()
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    assert(await pending.value).status==200 and await P.counts()==counts;answer=await E.saved_answer(key);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),'react');await page.screenshot(path=str(OUT/'mobile-ACK-recovered-full-loop.png'),full_page=True);record('return-mobile-ACK-lost-retry-full-loop',width=390,one_ticket=True)
   finally:rr._KLIEN.post=old;await ctx.close();await b.close()

async def edges():
 from hmu_core import Warehouse,PenempatanGudang
 async with Session()as db:
  db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang tujuan sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  p,q=await payload(c,supplier_id='2'),await payload(c,supplier_id='2');left=await send(c,p,native=True);right=await send(c,q);ids=[P.ident(x.json())for x in [left,right]]
  for tmp in [True,False]:
   ps=[await second_payload(c,id,tmp)for id in ids];await send(c,ps[0],ids[0],native=True);await send(c,ps[1],ids[1]);assert await state(ids[0])==await state(ids[1])
  assert(await V.raw(ids[1]))['ticket']['supplier_id']==2;record('supplier2-entire-loop-supplier-not-customer-parity')
  for condition in ['nonaktif','deleted']:
   p=await payload(c);before=await counts()
   async with Session()as db:await db.execute(text("UPDATE suppliers SET "+("status='nonaktif'"if condition=='nonaktif'else"deleted_at=now()")+" WHERE id=1"));await db.commit()
   try:z=await post(c,p);assert z.status_code==422 and await counts()==before,z.text
   finally:
    async with Session()as db:await db.execute(text("UPDATE suppliers SET status='aktif',deleted_at=NULL WHERE id=1"));await db.commit()
   record('inactive-or-deleted-supplier-no-master-ticket',condition=condition)
  p=await payload(c,pelanggan_id='2');z=await send(c,p);assert(await V.raw(P.ident(z.json())))['ticket']['supplier_id']==1;record('legacy-supplier-field-is-authoritative-extra-customer-field-ignored')
  for field in ['berat_kg','tara_per_karung_kg','tara_lain_kg']:
   for value in ['nan','inf','bukan-angka']:
    p=await payload(c,**{field:value});before=await counts();numbers=await P.numbers();os.environ[FLAG]='0';n=await post(c,p);os.environ[FLAG]='1';z=await post(c,p);assert n.status_code==z.status_code==422 and n.json()==z.json()and await counts()==before and await P.numbers()==numbers,(field,value,n.text,z.text)
    p[field]='5000'if field=='berat_kg'else'0';assert(await send(c,p)).status_code==200;record('legacy-first-parser-invalid-before-write-correct-same-key',field=field,value=value)
  ids=[P.ident((await send(c,await payload(c),native=n)).json())for n in [True,False]]
  for tmp in [True,False]:
   ps=[await second_payload(c,id,tmp)for id in ids]
   for p in ps:p['tara_per_karung_kg']='nan'
   await send(c,ps[0],ids[0],native=True);await send(c,ps[1],ids[1]);assert await state(ids[0])==await state(ids[1]);record('legacy-second-tare-ignored-native-parity',temporary=tmp)
  id=P.ident((await send(c,await payload(c))).json());p=await second_payload(c,id);p['jumlah_karung']='0';before=await counts();snapshot=await V.raw(id);z=await B.post(c,id,p);assert z.status_code==422 and await counts()==before and await V.raw(id)==snapshot;p['jumlah_karung']='200';assert(await send(c,p,id)).status_code==200;record('unlinked-return-needs-bags-correct-same-intent')
  # Backend and Python flags are intentionally different processes.
  id=P.ident((await send(c,await payload(c))).json());committed=await payload(c);answer=(await send(c,committed)).json();jobs=[(None,await payload(c)),(id,await second_payload(c,id,True)),(id,await second_payload(c,id,False))]
  await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
  try:
   for id,p in jobs:
    before=await counts();z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==409 and await counts()==before,z.text;record('backend-off-holds-uncommitted-intent',stage='first'if id is None else p['aksi'])
   before=await counts();assert(await post(c,committed)).json()==answer and await counts()==before;record('backend-off-replays-committed-receipt')
  finally:await rr.tutup();await rr.mulai()
  import transfer_identity_entry as TI
  p=await TI.payload(c);z=await TR.send(c,p);id=P.ident(z.json())
  for tmp in [True,False]:p=await TR.second_payload(c,id,tmp);await TR.send(c,p,id)
  record('transfer93-full-loop-regression-shared-dispatch')
  import return_incoming_entry as RI
  q=await RI.payload(c);answer=await RI.send(c,q);rid=P.ident(answer.json())
  for tmp in [True,False]:body=await RI.second_payload(c,rid,tmp);await RI.send(c,body,rid)
  assert(await V.raw(rid))['ticket']['arah']=='RETUR_MASUK';record('return94-incoming-full-loop-preserved')

  ids=[P.ident((await send(c,await payload(c),native=n)).json())for n in [True,False]]
  ps=[await second_payload(c,id)for id in ids]
  for p in ps:p['berat_kg']='4000'
  before=await counts();snapshots=[await V.raw(id)for id in ids];os.environ[FLAG]='0';left=await B.post(c,ids[0],ps[0]);os.environ[FLAG]='1';right=await B.post(c,ids[1],ps[1]);assert left.status_code==right.status_code==422 and await counts()==before
  for id,snapshot in zip(ids,snapshots):assert await V.raw(id)==snapshot
  for i,(id,p)in enumerate(zip(ids,ps)):p['berat_kg']='15000';await send(c,p,id,native=i==0)
  assert await state(ids[0])==await state(ids[1]);record('outgoing-direction-empty-must-be-less-than-loaded-correct-same-key')
  # Distinct valid RTS intents cross 999 without borrowing the MSK/TRF counter.
  async with Session()as db:await db.execute(text("UPDATE timbangan_nomor SET n=999 WHERE awalan='RTS'"));await db.commit()
  ps=[await payload(c)for _ in range(2)];zs=await asyncio.gather(*(send(c,p)for p in ps));ts=[(await V.raw(P.ident(z.json())))['ticket']for z in zs];assert len({t['kode']for t in ts})==2 and sorted(t['kode'].rsplit('-',1)[1]for t in ts)==['1000','1001'];record('RTS-two-independent-intents-number-boundary1000')
  assert await D.outside()==protected;record('all-unrelated-stock-receipt-alias-data-invariant',tables=len(protected))

async def bulk_boundaries():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for status in ['diajukan','dibatalkan']:
   source=await source_ticket(c);p=await payload(c,jumlah_karung='0');id=P.ident((await send(c,p)).json())
   async with Session()as db:
    rec=await link_header(db,id,source,status)
    stock=await db.scalar(text("INSERT INTO byproduct_stock(warehouse_id,jenis_produk,source_type,source_id,berat_kg,tanggal,waktu,status,input_by) VALUES(1,'bekatul','fixture',:source,10000,current_date,now(),'tersedia',1) RETURNING id"),{'source':source})
    await db.execute(text("INSERT INTO retur_supplier_items(retur_supplier_id,kunci_sumber,byproduct_stock_id,warehouse_id,jumlah,satuan,bobot_kg,tipe_pool,jenis_produk,snapshot) VALUES(:rec,:key,:stock,1,10000,'kg',10000,'byproduct','bekatul','{}'::json)"),{'rec':rec,'key':'FIX-'+uuid.uuid4().hex,'stock':stock});await db.commit()
   outside=await D.outside();before=await counts();z=await c.get(f'/timbangan/tiket/{id}?mode=native');assert z.status_code==200
   if status=='diajukan':assert 'name="jumlah_karung"'not in z.text
   p=await second_payload(c,id);p['jumlah_karung']='0';calls=[];old=rr._KLIEN.post
   async def spy(*a,**kw):
    if a[0]==SECOND:calls.append(a[0])
    return await old(*a,**kw)
   rr._KLIEN.post=spy
   try:z=await B.post(c,id,p);assert not calls and z.status_code==(200 if status=='diajukan'else 422),z.text
   finally:rr._KLIEN.post=old
   raw=await V.raw(id);assert raw['ticket']['status_tiket']==('SELESAI'if status=='diajukan'else'TERBUKA')and float(raw['ticket']['timbang1_kg'])==5000
   if status=='diajukan':assert raw['ticket']['jumlah_karung']==0 and float(raw['ticket']['berat_barang_kg'])==10000 and len(raw['audits'])==2
   else:assert await counts()==before and raw['ticket']['timbang2_kg']is None
   assert await D.outside()==outside;record('linked-bulk-or-cancelled-remains-Native-stock-ledger-invariant',status=status,zero_bags=status=='diajukan')
  # Also guard the source-side pointer: never migrate a ticket already referenced as a receipt source.
  source=await source_ticket(c);id=P.ident((await send(c,await payload(c))).json())
  async with Session()as db:
   rec=await link_header(db,id,source);await db.execute(text('UPDATE retur_supplier SET timbangan_transaksi_id=NULL,penerimaan_tiket_id=:id WHERE id=:rec'),{'id':id,'rec':rec});await db.commit()
  old=rr._KLIEN.post;calls=[]
  async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
  rr._KLIEN.post=spy
  try:z=await B.post(c,id,await second_payload(c,id,True));assert z.status_code==200 and not calls,z.text
  finally:rr._KLIEN.post=old
  record('historical-source-pointer-conservatively-Native')

async def main():
 from app.timbangan import klien_produksi
 original=klien_produksi._minta;writes=[];reads=[]
 async def boundary(*a,**kw):
  if a[0]=='GET':assert not klien_produksi.terkonfigurasi();reads.append(a[1]);return await original(*a,**kw)
  writes.append(a[0]);raise AssertionError('No PadiFlow writes in unlinked Return unit')
 klien_produksi._minta=boundary
 try:
  await D.seed()
  from hmu_core import Supplier
  async with Session()as db:db.add(Supplier(id=2,nama_supplier='Pemasok kedua sintetis',kledo_contact_id=992));await db.commit()
  await rr.mulai();assert rr._KEMAMPUAN.get('first_return_outgoing_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='transactions':await transactions()
  elif phase=='gates':await gates()
  elif phase=='edges':await edges()
  elif phase=='bulk':await bulk_boundaries()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:raise AssertionError('Unknown phase')
  assert not writes;record('no-PadiFlow-write',count=0,unconfigured_reads=len(reads))
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:klien_produksi._minta=original;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
