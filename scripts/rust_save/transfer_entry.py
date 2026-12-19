"""One manual Transfer operator loop, isolated PostgreSQL and synthetic fixtures only."""
import os,sys,asyncio,json,re,uuid,hashlib,base64,hmac
from pathlib import Path
import httpx
from sqlalchemy import text,select
import first_incoming_entry as X
import first_external_entry as EX
X.KINDS=('GABAH_BASAH','GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK')
B,A,P,V,E=X.B,X.A,X.P,X.V,X.E
ROOT,OUT,C,Session,rr,T=X.ROOT,X.OUT,X.C,X.Session,X.rr,X.T
FLAG='TERAFLOW_RUST_TRANSFER_SIMPAN';FIRST='/api/v1/transfer/simpan-pertama';SECOND='/api/v1/timbang-kedua/simpan';PATH='/timbangan/timbang/TRANSFER';results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def seed():
 await X.seed()
 from hmu_core import Warehouse,Silo,PenempatanGudang
 async with Session()as db:
  db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang tujuan sintetis',aktif=True));await db.flush()
  db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.flush()
  db.add(Silo(id=3,warehouse_id=2,nama_silo='Silo sintetis',kapasitas_ton=100,status='kosong',jenis_isi='pk',aktif=True));await db.commit()
async def payload(c,target='gudang:2',plate=True,**opts):
 z=await c.get(PATH+'?mode=native');assert z.status_code==200,z.text[:150]
 key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',z.text).group(1)
 return dict(kunci=key,lintasan_format='1',transfer_asal='1',transfer_tujuan=target,berat_kg='15000',nomor_polisi='W 123 UJ'if plate else'',nama_sopir='Sopir sintetis',jumlah_karung='200',tara_per_karung_kg='0,25',berat_acuan_kg='0',tara_lain_kg='0',waktu=X.STAMP,catatan='Catatan sintetis',**opts)
async def post(c,p,**headers):return await c.post(PATH,data=p,headers=A.headers(p,**headers))
async def second_payload(c,id,temporary=False,**opts):return await B.payload(c,id,aksi='sementara'if temporary else'selesai',berat_kg='5100'if temporary else'5000',jumlah_karung='200',tara_per_karung_kg='0,25',berat_acuan_kg='0',nomor_acuan='',waktu=X.STAMP,**opts)
async def send(c,p,id=None,native=False,parallel=1):
 os.environ[FLAG]='0'if native else'1'
 try:zs=await asyncio.gather(*((post(c,p)if id is None else B.post(c,id,p))for _ in range(parallel)))
 finally:os.environ[FLAG]='1'
 hdr='x-teraflow-transfer-first-writer'if id is None else'x-teraflow-transfer-'+('draft'if p['aksi']=='sementara'else'second')+'-writer'
 assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs]
 assert(zs[0].headers.get(hdr)=='laravel-rust')is(not native),(hdr,zs[0].headers)
 return zs[0]
async def state(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None)
 r=await V.raw(id);d['lintasan_transfer']=r['ticket']['lintasan_transfer'];d['audits']=[dict(aksi=a['aksi'],ringkasan=a['ringkasan'],sesudah=json.loads(a['nilai_sesudah']))for a in r['audits']]
 assert r['ticket']['arah']=='TRANSFER'and r['ticket']['pengiriman_pk_id']is None and r['ticket']['pengiriman_snapshot']is None
 return d
async def outside():
 d=await P.outside();d.pop('timbangan_pemeriksaan');return d
async def rollback(c,id,path,p,answer):
 f=ROOT/'tools'/f'transfer-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,path=path,payload=p,answer=answer)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/transfer_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release84-reader')});assert await child.wait()==0
 finally:f.unlink(missing_ok=True)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await outside()
  for target in ['gudang:2','silo:3']:
   for plate in [True,False]:
    p,q=await payload(c,target,plate),await payload(c,target,plate);n=await send(c,p,native=True);before=await P.counts();z=await send(c,q,parallel=4);await X.delta(before,await P.counts());a,b=P.ident(n.json()),P.ident(z.json());assert await state(a)==await state(b),{k:(v,(await state(b)).get(k))for k,v in(await state(a)).items()if v!=(await state(b)).get(k)};initial=(await V.raw(b))['ticket'];stages=[(PATH,q,z.json())]
    record('transfer-first-native-rust-parity-four-parallel',target=target,plate=plate,one_ticket_audit=True)
    # The original route is frozen even if master names/activity change after first weighing.
    async with Session()as db:await db.execute(text("UPDATE warehouses SET aktif=false,nama_gudang='Master diganti' WHERE id=2"));await db.execute(text("UPDATE silos SET aktif=false,nama_silo='Master silo diganti' WHERE id=3"));await db.commit()
    try:
     for temporary in [True,False]:
      p1,p2=await second_payload(c,a,temporary),await second_payload(c,b,temporary);await send(c,p1,a,native=True);r=await send(c,p2,b,parallel=4);assert await state(a)==await state(b),{k:(v,(await state(b)).get(k))for k,v in(await state(a)).items()if v!=(await state(b)).get(k)};stages.append((f'/timbangan/tiket/{b}',p2,r.json()));record('transfer-second-native-rust-parity-parallel',stage='draft'if temporary else'final',target=target,plate=plate)
     final=await V.raw(b);t=final['ticket'];assert t['status_tiket']=='SELESAI'and len(final['audits'])==3 and not final['steps'];assert float(t['timbang1_kg'])==15000 and float(t['timbang2_kg'])==5000 and float(t['netto_timbangan_kg'])==10000 and float(t['total_tara_kg'])==50 and float(t['berat_barang_kg'])==9950
     assert all(t[f]==initial[f]for f in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','kendaraan_id','nomor_polisi','nama_sopir','lintasan_transfer','aturan_snapshot'])
     counts,numbers=await P.counts(),await P.numbers()
     for path,body,answer in stages:
      r=await c.post(path,data=body,headers=A.headers(body));assert r.status_code==200 and r.json()==answer and await P.counts()==counts and await V.raw(b)==final,r.text
      r=await c.post(path,data={**body,'berat_kg':'1234'},headers=A.headers(body));assert r.status_code==409 and await P.numbers()==numbers and await V.raw(b)==final
      await rollback(c,b,path,body,answer);assert await P.counts()==counts and await V.raw(b)==final
     record('transfer-full-loop-replay-rollback84-frozen-route',target=target,plate=plate,ticket=b,transaction_audits=3,local_receipts=3,physical_readings=[15000,5000],netto=10000,goods=9950)
    finally:
     async with Session()as db:await db.execute(text("UPDATE warehouses SET aktif=true,nama_gudang='Gudang tujuan sintetis' WHERE id=2"));await db.execute(text("UPDATE silos SET aktif=true,nama_silo='Silo sintetis' WHERE id=3"));await db.commit()
  # Distinct forms remain distinct, and each replay returns its own receipt.
  p,q=await payload(c),await payload(c);zs=await asyncio.gather(send(c,p),send(c,q));assert P.ident(zs[0].json())!=P.ident(zs[1].json());counts=await P.counts()
  for body,z in zip([p,q],zs):assert(await send(c,body)).json()==z.json()
  assert await P.counts()==counts;record('two-independent-transfer-intents-two-tickets')
  # Each stage may commit with an ACK lost; retry must reuse the canonical receipt.
  id=None
  for stage in ['first','draft','final']:
   p=await payload(c)if id is None else await second_payload(c,id,stage=='draft');old=rr._KLIEN.post;endpoint=FIRST if id is None else SECOND
   async def lost(*args,**kw):
    z=await old(*args,**kw)
    if args[0]==endpoint:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic Transfer committed ACK lost')
    return z
   rr._KLIEN.post=lost
   try:z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=old
   counts,numbers=await P.counts(),await P.numbers();z=await send(c,p,id);id=P.ident(z.json());assert await P.counts()==counts and await P.numbers()==numbers;record('transfer-ACK-lost-canonical-retry',stage=stage)
  # Draft versus final: serialization or an explicit stale result, never two final audits.
  z=await send(c,await payload(c));id=P.ident(z.json());p,q=await second_payload(c,id,True),await second_payload(c,id,False);rs=await asyncio.gather(B.post(c,id,p),B.post(c,id,q));assert all(z.status_code in(200,409,422)for z in rs),[(z.status_code,z.text)for z in rs]
  if rs[1].status_code!=200:assert(await B.post(c,id,q)).status_code==200
  raw=await V.raw(id);assert raw['ticket']['status_tiket']=='SELESAI'and sum(a['aksi']=='SIMPAN_TIMBANG_2'for a in raw['audits'])==1;record('transfer-draft-final-race',statuses=[z.status_code for z in rs],one_final_audit=True)
  # Representative input/rounding parity, including quantity and capacity errors.
  for opts in [{'berat_kg':'123,4567','jumlah_karung':'3'},{'berat_kg':'0,0005'},{'jumlah_karung':'0','tara_lain_kg':'2,5'}]:
   p,q=await payload(c),await payload(c);p.update(opts);q.update(opts);n=await send(c,p,native=True);z=await send(c,q);assert await state(P.ident(n.json()))==await state(P.ident(z.json()));record('transfer-first-rounding-parity',input=opts)
  for opts in [{'berat_kg':'0'},{'berat_kg':'nan'},{'jumlah_karung':'1,5'},{'berat_kg':'1000001'}]:
   p=await payload(c);p.update(opts);counts,numbers=await P.counts(),await P.numbers();os.environ[FLAG]='0';n=await post(c,p);os.environ[FLAG]='1';z=await post(c,p);assert z.status_code==n.status_code==422 and await P.counts()==counts and await P.numbers()==numbers,(n.text,z.text);record('transfer-invalid-no-ticket-number',input=opts)
  # DAO extraction keeps all existing Incoming kinds on their same first unit.
  for k in list(X.KINDS)+list(E.KINDS):
   p,q=await X.payload(c,k),await X.payload(c,k);flag=X.FLAG if k in X.KINDS else EX.FLAG;os.environ[flag]='0';n=await X.post(c,k,p);os.environ[flag]='1';z=await X.post(c,k,q);assert n.status_code==z.status_code==200,(k,n.text,z.text);assert await X.state(P.ident(n.json()))==await X.state(P.ident(z.json())) if k in X.KINDS else await A.state(P.ident(n.json()))==await A.state(P.ident(z.json()));record('shared-first-unit-incoming-regression',kind=k)
  # Counter stems do not collide with MSK and retain uniqueness beyond 999.
  async with Session()as db:await db.execute(text("UPDATE timbangan_nomor SET n=999 WHERE awalan='TRF'"));await db.commit()
  ps=[await payload(c)for _ in range(2)];msk=await X.payload(c,X.KINDS[0]);rs=await asyncio.gather(*(send(c,p)for p in ps),X.post(c,X.KINDS[0],msk));assert all(z.status_code==200 for z in rs)
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_([P.ident(z.json())for z in rs]))))
  assert len(set(codes))==3 and any(s.endswith('-1000')for s in codes)and any(s.endswith('-1001')for s in codes);record('transfer-msk-prefix-separation-beyond999',codes=codes)
  assert await outside()==protected;record('transfer-no-stock-order-pf-receipt-master-effects',outside_tables=len(protected),physical_not_normative=True)
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for gate in ['flag','capability','old84']:
   binary=os.environ['TERAFLOW_RUST_BIN'];caps=dict(rr._KEMAMPUAN);calls=[];old=rr._KLIEN.post
   async def spy(*args,**kw):
    if args[0]in(FIRST,SECOND):calls.append(args[0])
    return await old(*args,**kw)
   if gate=='old84':
    await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release84-reader');await rr.mulai();old=rr._KLIEN.post
   elif gate=='flag':os.environ[FLAG]='0'
   else:
    for k in ['first_transfer_manual_v1','second_transfer_manual_draft_v1','second_transfer_manual_save_v1']:rr._KEMAMPUAN.pop(k,None)
   rr._KLIEN.post=spy
   try:
    p=await payload(c);z=await post(c,p);assert z.status_code==200 and z.headers.get('x-teraflow-transfer-first-writer')is None,z.text;id=P.ident(z.json())
    for tmp in [True,False]:
     p=await second_payload(c,id,tmp);z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')is None,z.text
    assert not calls
   finally:
    rr._KLIEN.post=old;rr._KEMAMPUAN=caps;os.environ[FLAG]='1'
    if gate=='old84':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
   record('transfer-native-before-dispatch',gate=gate,whole_loop=True)
  for label,sql,restore in [('warehouse',"UPDATE warehouses SET aktif=false WHERE id=2","UPDATE warehouses SET aktif=true WHERE id=2"),('silo',"UPDATE silos SET actif=false WHERE id=3".replace('actif','aktif'),"UPDATE silos SET aktif=true WHERE id=3"),('role',f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'")]:
   p=await payload(c,'silo:3');counts,numbers=await P.counts(),await P.numbers();old=rr._KLIEN.post
   async def stale(*args,**kw):
    if args[0]==FIRST:
     async with Session()as db:await db.execute(text(sql));await db.commit()
    return await old(*args,**kw)
   rr._KLIEN.post=stale
   try:z=await post(c,p);assert z.status_code==(403 if label=='role'else 409)and await P.counts()==counts and await P.numbers()==numbers,z.text
   finally:
    rr._KLIEN.post=old
    async with Session()as db:await db.execute(text(restore));await db.commit()
   assert(await send(c,p)).status_code==200;record('transfer-stale-before-first-atomic',master=label)
  for stage in ['first','draft','final']:
   id=None if stage=='first'else P.ident((await send(c,await payload(c))).json());p=await payload(c)if id is None else await second_payload(c,id,stage=='draft');counts,numbers=await P.counts(),await P.numbers();before=await V.raw(id)if id else None;old=rr._KLIEN.post;endpoint=FIRST if id is None else SECOND
   async def foreign(*args,**kw):
    if args[0]==endpoint:
     headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
    return await old(*args,**kw)
   rr._KLIEN.post=foreign
   try:z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==403 and await P.counts()==counts and await P.numbers()==numbers,z.text
   finally:rr._KLIEN.post=old
   z=await post(c,p,**{'x-timbangan-akun':'102'})if id is None else await B.post(c,id,p,**{'x-timbangan-akun':'102'});assert z.status_code==403 and await P.counts()==counts
   if id:assert await V.raw(id)==before
   record('transfer-cross-company-and-actor-rejected',stage=stage,http=403)
  for stage in ['first','draft','final']:
   id=None if stage=='first'else P.ident((await send(c,await payload(c))).json());p=await payload(c)if id is None else await second_payload(c,id,stage=='draft');counts,numbers=await P.counts(),await P.numbers();before=await V.raw(id)if id else None
   for fault in (['cargo','audit']if id is None else['audit']):
    table='timbangan_muatan'if fault=='cargo'else'timbangan_audit'
    async with Session()as db:await db.execute(text("CREATE FUNCTION fixture_fail_transfer() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic transfer rollback'; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_fail_transfer BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_fail_transfer()'));await db.commit()
    try:z=await post(c,p)if id is None else await B.post(c,id,p);assert z.status_code==503 and await P.counts()==counts and await P.numbers()==numbers,z.text
    finally:
     async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_fail_transfer ON {table}'));await db.execute(text('DROP FUNCTION fixture_fail_transfer()'));await db.commit()
    if id:assert await V.raw(id)==before
    record('transfer-whole-unit-rollback',stage=stage,fault=fault)
   assert(await send(c,p,id)).status_code==200
  # Source-compatible flags: backend refuses new work, frontend may not fall through.
  await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
  try:p=await payload(c);counts,numbers=await P.counts(),await P.numbers();z=await post(c,p);assert z.status_code==409 and await P.counts()==counts and await P.numbers()==numbers,z.text
  finally:await rr.tutup();await rr.mulai()
  z=await send(c,p);counts=await P.counts();os.environ[FLAG]='0'
  try:assert(await post(c,p)).json()==z.json()and await P.counts()==counts
  finally:os.environ[FLAG]='1'
  record('transfer-backend-off-new-work-held-receipt-replay')
async def prepare(page,origin,target,plate,mode):
 from playwright.async_api import expect
 await page.goto(origin+'/timbangan/pilih/TRANSFER');link=page.locator('a[href="'+PATH+'"]');await expect(link).to_have_count(1);await link.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0)
 for d in await page.locator('form[data-simpan-luring] details').all():
  if not await d.get_attribute('open'):await d.locator('summary').first.click()
 await page.locator('select[name="transfer_asal"]').select_option('1');await page.locator('select[name="transfer_tujuan"]').select_option(target)
 for name,value in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'if plate else''),('nama_sopir','Sopir sintetis'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('waktu',X.STAMP),('catatan','Catatan sintetis')]:await page.locator('[name="'+name+'"]').fill(value)
 return await page.locator('[name="kunci"]').input_value()
async def finish_ui(page,origin,id,mode):
 from playwright.async_api import expect
 await X.check_open(page,origin,id);await page.locator(f'a[href="/timbangan/tiket/{id}"]').click();initial=(await V.raw(id))['ticket']
 for temporary in [True,False]:
  await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(0)
  for d in await page.locator('form[data-simpan-luring] details').all():
   if not await d.get_attribute('open'):await d.locator('summary').first.click()
  for name,value in [('berat_kg','5100'if temporary else'5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
  key=await page.locator('[name="kunci"]').input_value()
  async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="'+('sementara'if temporary else'selesai')+'"]').click()
  z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-transfer-'+('draft'if temporary else'second')+'-writer')=='laravel-rust'and P.ident(answer)==id
  await page.wait_for_url('**/timbangan/'+('tiket/'if temporary else'transaksi/')+str(id)+'?ok=*');raw=await V.raw(id);assert raw['ticket']['status_tiket']==('TERBUKA'if temporary else'SELESAI')and len(raw['audits'])==(2 if temporary else 3)
 raw=await V.raw(id);assert all(raw['ticket'][k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','lintasan_transfer','aturan_snapshot','kendaraan_id'])and float(raw['ticket']['netto_timbangan_kg'])==10000
 await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
async def context(browser,origin,width):
 ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());return ctx
async def browser():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for target in ['gudang:2','silo:3']:
     for mode,width,plate in [('native',390,True),('react',390,False),('native',1280,False),('react',1280,True)]:
      index+=1
      if index<=int(os.getenv('UI_SKIP','0')):continue
      os.environ['TERAFLOW_REACT_TRANSFER_UI']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';ctx=await context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=target.replace(':','-')+'-'+mode+'-'+str(width)
      try:
       key=await prepare(page,origin,target,plate,mode);await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-transfer-first-writer')=='laravel-rust';id=P.ident(answer);await finish_ui(page,origin,id,mode);await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True);assert not errors,errors;record('transfer-operator-selection-first-draft-finish-detail-history',target=target,mode=mode,width=width,plate=plate,same_ticket=id,audits=3)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:await ctx.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import socket,uvicorn
 async def build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 # Same loaded document, same origin, same queue/key: old #84 offline intent dispatched after replacement.
 for target,mode,width,stage in [(t,m,w,a)for t,m,w in [('gudang:2','native',390),('silo:3','react',1280)]for a in ['first','draft','final']]:
  os.environ['TERAFLOW_REACT_TRANSFER_UI']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/('old84-'+mode+'-'+stage+'.log')).open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/transfer_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release84-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='76b80c68282b70e199a6956e7bf76f229cafdf91';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact84 server did not start')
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
      for name,value in [('berat_kg','5100'if stage=='draft'else'5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
      key=await page.locator('[name="kunci"]').input_value();postpath=f'/timbangan/tiket/{id}';button=page.locator('button[value="'+('sementara'if stage=='draft'else'selesai')+'"]');initial=(await V.raw(id))['ticket']
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();await ctx.set_offline(True);await button.click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+postpath)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-transfer-'+('first'if stage=='first'else'draft'if stage=='draft'else'second')+'-writer')=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc
     if stage=='first':await X.delta(before,await P.counts())
     else:
      raw=await V.raw(id);assert P.ident(answer)==id and len(raw['audits'])==2 and raw['ticket']['status_tiket']==('TERBUKA'if stage=='draft'else'SELESAI')and all(raw['ticket'][k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','lintasan_transfer','aturan_snapshot']);after=await P.counts();assert after['timbangan_transaksi']==before['timbangan_transaksi']and after['timbangan_audit']==before['timbangan_audit']+1 and after['timbangan_kiriman']==before['timbangan_kiriman']+1
     await page.screenshot(path=str(OUT/('cutover84-'+mode+'-'+stage+'.png')),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     if stage=='first':await finish_ui(page,origin,P.ident(answer),mode)
     else:await page.wait_for_url('**'+postpath+'?ok=*'if stage=='draft'else'**/timbangan/transaksi/'+str(id)+'?ok=*')
     record('transfer-exact84-queue-same-tab-cutover',mode=mode,width=width,stage=stage,same_origin_document_key=True)
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()
 # Mobile UI committed first-weigh ACK loss, then retry original queued item.
 os.environ['TERAFLOW_REACT_TRANSFER_UI']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());old=rr._KLIEN.post
   try:
    key=await prepare(page,origin,'silo:3',True,'react');before=await P.counts()
    async def lost(*args,**kw):
     z=await old(*args,**kw)
     if args[0]==FIRST:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic mobile Transfer ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    assert(await pending.value).status==503;rr._KLIEN.post=old;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await X.delta(before,await P.counts());counts=await P.counts()
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    assert(await pending.value).status==200 and await P.counts()==counts;answer=await E.saved_answer(key);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),'react');await page.screenshot(path=str(OUT/'mobile-ACK-recovered-full-loop.png'),full_page=True);record('transfer-mobile-ACK-lost-retry-full-loop',width=390,one_ticket=True)
   finally:rr._KLIEN.post=old;await ctx.close();await b.close()
async def boundaries():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);old=rr._KLIEN.post;calls=[]
  async def spy(*args,**kw):
   if args[0]in(FIRST,SECOND):calls.append(args[0])
   return await old(*args,**kw)
  rr._KLIEN.post=spy
  try:
   p=await payload(c);z=await c.post(PATH,data=p);assert z.status_code==303 and not calls;id=int(z.headers['location'].split('?')[0].rsplit('/',1)[1]);counts=await P.counts();z=await post(c,p);assert z.status_code==200 and P.ident(z.json())==id and not calls and(await P.counts())['timbangan_audit']==counts['timbangan_audit'];record('transfer-noqueue-first-native-queued-original-replay')
   for opts in [{'transfer_asal':'2'},{'transfer_tujuan':'silo:999'},{'transfer_tujuan':'gudang:1'},{'lintasan_format':'0','pihak_nama':'Lintasan lama sintetis'}]:
    p=await payload(c);p.update(opts);z=await post(c,p);assert not calls and z.headers.get('x-teraflow-transfer-first-writer')is None;record('transfer-invalid-or-legacy-route-native-before-dispatch',fields=opts,http=z.status_code)
   # Existing manual free-text tickets keep Native; no new writer handles them.
   async with Session()as db:t=await db.get(T,id);t.lintasan_transfer=None;await db.commit()
   p=await second_payload(c,id,True);z=await B.post(c,id,p);assert z.status_code==200 and not calls and z.headers.get('x-teraflow-second-writer')is None,z.text;record('transfer-legacy-ticket-native-second')
  finally:rr._KLIEN.post=old
async def races():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  from app.timbangan import klien_produksi
  calls=[];original_request=klien_produksi._minta
  async def no_external(*args,**kw):calls.append((args,kw));raise AssertionError('manual Transfer must not call PadiFlow')
  klien_produksi._minta=no_external
  for mode in ['queued','plain']:
   p=await payload(c);counts=await P.counts();old=rr._KLIEN.post;ran=False
   async def native_wins(*args,**kw):
    nonlocal ran
    if args[0]==FIRST and not ran:
     ran=True;os.environ[FLAG]='0'
     try:z=await post(c,p)if mode=='queued'else await c.post(PATH,data=p);assert z.status_code==(200 if mode=='queued'else 303),z.text
     finally:os.environ[FLAG]='1'
     from app.timbangan.transfer_ui.write.first import proof
     wire=kw['json']['payload'];plan=json.loads(wire);kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(wire.encode()).hexdigest()})
    return await old(*args,**kw)
   rr._KLIEN.post=native_wins
   try:z=await post(c,p);assert z.status_code==(200 if mode=='queued'else 409),z.text
   finally:rr._KLIEN.post=old
   after=await P.counts();assert after['timbangan_transaksi']==counts['timbangan_transaksi']+1 and after['timbangan_audit']==counts['timbangan_audit']+1;z=await post(c,p);assert z.status_code==200;final=await P.counts();assert final['timbangan_transaksi']==after['timbangan_transaksi']and final['timbangan_audit']==after['timbangan_audit'];record('transfer-native-wins-after-preflight',mode=mode,one_ticket_audit=True)
  # Stale second-weigh snapshots and revoked access may not consume a receipt.
  for stage in ['draft','final']:
   id=P.ident((await send(c,await payload(c))).json())
   for label,sql,restore,expected in [('ticket',f'UPDATE timbangan_transaksi SET terkunci=true WHERE id={id}',f'UPDATE timbangan_transaksi SET terkunci=false WHERE id={id}',409),('role',f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'",403)]:
    p=await second_payload(c,id,stage=='draft');counts=await P.counts();old=rr._KLIEN.post
    async def stale(*args,**kw):
     if args[0]==SECOND:
      async with Session()as db:await db.execute(text(sql));await db.commit()
     return await old(*args,**kw)
    rr._KLIEN.post=stale
    try:z=await B.post(c,id,p);assert z.status_code==expected and await P.counts()==counts,z.text
    finally:
     rr._KLIEN.post=old
     async with Session()as db:await db.execute(text(restore));await db.commit()
    record('transfer-second-stale-or-revoked-no-receipt',stage=stage,kind=label,http=expected)
  # Backend flag rollback holds both second-stage intents before any local mutation.
  for temporary in [True,False]:
   id=P.ident((await send(c,await payload(c))).json());p=await second_payload(c,id,temporary);counts=await P.counts();before=await V.raw(id);await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
   try:z=await B.post(c,id,p);assert z.status_code==409 and await P.counts()==counts and await V.raw(id)==before,z.text
   finally:await rr.tutup();await rr.mulai()
   assert(await send(c,p,id)).status_code==200;record('transfer-second-backend-off-atomic-retry',temporary=temporary)
  assert not calls;klien_produksi._minta=original_request;record('transfer-independent-pf-http-never-called')
async def regressions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for family in ['regular','jasa','bebas']:
   ids=[]
   for _ in range(2):
    async with Session()as db:
     actor=await db.get(B.TimbanganAkun,101);t=await B.service.simpan_timbang_pertama(db,akun=actor,data=B.service.InputTimbang(kunci=str(uuid.uuid4()),arah='BEBAS'if family=='bebas'else'MASUK',jenis_kode='BEBAS'if family=='bebas'else'GABAH_KERING'if family=='jasa'else'GABAH_BASAH',jasa=family=='jasa',pelanggan_id=1 if family=='jasa'else None,supplier_id=None if family=='jasa'else 1,berat_kg=15000,nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis',muatan=[B.service.InputMuatan(jenis_kode='BEBAS'if family=='bebas'else'GABAH_KERING'if family=='jasa'else'GABAH_BASAH',jumlah_karung=200,tara_per_karung_kg=.25,berat_acuan_kg=0 if family=='bebas'else 9900)]));t.timbang1_waktu-=X.timedelta(minutes=10);await db.commit();ids.append(t.id)
   for temporary in [True,False]:
    flag=('TERAFLOW_RUST_SIMPAN_SEMENTARA'if temporary else'TERAFLOW_RUST_SIMPAN_KEDUA')+('_JASA'if family=='jasa'else'_BEBAS'if family=='bebas'else'')
    left,right=[await B.payload(c,id,aksi='sementara'if temporary else'selesai',berat_kg='5100'if temporary else'5000')for id in ids]
    if family=='bebas':
     for body in [left,right]:body.pop('berat_acuan_kg',None);body.pop('nomor_acuan',None)
    os.environ[flag]='0';n=await B.post(c,ids[0],left);os.environ[flag]='1';z=await B.post(c,ids[1],right);assert n.status_code==z.status_code==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'and z.headers.get('x-teraflow-transfer-second-writer')is None,(n.text,z.text)
    assert await B.snapshot(ids[0])==await B.snapshot(ids[1]);record('existing-second-writer-native-rust-regression',family=family,temporary=temporary)
async def main():
 try:
  await seed();await rr.mulai();assert all(rr._KEMAMPUAN.get(k)is True for k in ['first_transfer_manual_v1','second_transfer_manual_draft_v1','second_transfer_manual_save_v1'])
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='gates':await gates()
  elif phase=='regressions':await regressions()
  elif phase=='races':await races()
  elif phase=='boundaries':await boundaries()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
