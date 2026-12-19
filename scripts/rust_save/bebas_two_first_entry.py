"""Synthetic BEBAS two-weigh first gap; once and second-stage writers stay unchanged."""
import os,sys,asyncio,json,re,uuid,hashlib,base64,hmac,socket
from pathlib import Path
import httpx
from sqlalchemy import text,select
import first_incoming_entry as X
B,A,P,V,E=X.B,X.A,X.P,X.V,X.E
ROOT,OUT,C,Session,rr,T=X.ROOT,X.OUT,X.C,X.Session,X.rr,X.T
KINDS=('BEBAS',);FLAG='TERAFLOW_RUST_BEBAS_DUA_PERTAMA';ENDPOINT='/api/v1/jasa-timbang/simpan-pertama-dua';results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
def path(k):return '/timbangan/timbang/BEBAS'
async def payload(c,k,customer=1,**opts):
 z=await c.get(path(k)+'?mode=native');assert z.status_code==200,z.text[:150];key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',z.text).group(1)
 return {**dict(kunci=key,berat_kg='15000',supplier_id=str(customer),cara_timbang='DUA_KALI',nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis',jumlah_karung='200',tara_per_karung_kg='0,25',tara_lain_kg='1,25',waktu=X.STAMP,catatan='Catatan sintetis'),**opts}
async def post(c,k,p,**h):return await c.post(path(k),data=p,headers=A.headers(p,**h))
async def first(c,k,p,native=False,parallel=1):
 os.environ[FLAG]='0'if native else'1'
 try:zs=await asyncio.gather(*(post(c,k,p)for _ in range(parallel)))
 finally:os.environ[FLAG]='1'
 assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs]
 assert(zs[0].headers.get('x-teraflow-bebas-two-first-writer')=='laravel-rust')is(not native)
 return zs[0]
async def state(id,customer):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None);r=await V.raw(id);t=r['ticket'];assert t['jasa']is False and t['pelanggan_id']==customer and t['supplier_id']is None and t['jasa_id']is None and t['arah']=='BEBAS';d['audits']=[dict(aksi=a['aksi'],ringkasan=a['ringkasan'],sesudah=json.loads(a['nilai_sesudah']))for a in r['audits']];assert d['process']['jenis_pemilik']=='pabrik'and d['process']['id_pemilik']is None;return d
async def outside():
 d=await P.outside();d.pop('timbangan_pemeriksaan');return d
async def second(c,id,temporary,native=False,**opts):
 p=await B.payload(c,id,aksi='sementara'if temporary else'selesai',berat_kg='5100'if temporary else'5000',waktu=X.STAMP,**opts);p.pop('berat_acuan_kg',None);p.pop('nomor_acuan',None);flag='TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS'if temporary else'TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS';os.environ[flag]='0'if native else'1'
 try:z=await B.post(c,id,p)
 finally:os.environ[flag]='1'
 assert z.status_code==200 and(z.headers.get('x-teraflow-second-writer')=='laravel-rust')is(not native),z.text
 return p,z.json()
async def rollback(id,k,p,answer):
 f=ROOT/'tools'/f'bebas-two-first-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,path=path(k),payload=p,answer=answer)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_two_first_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release86-reader')});assert await child.wait()==0
 finally:f.unlink(missing_ok=True)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await outside()
  for k in KINDS:
   if not(C==41 and os.getenv('API_RESUME')):
    for customer,plate in [(1,True),(1,False),(2,True),(2,False)]:
     p,q=await payload(c,k,customer,nomor_polisi='W 123 UJ'if plate else''),await payload(c,k,customer,nomor_polisi='W 123 UJ'if plate else'');n=await first(c,k,p,True);counts=await P.counts();z=await first(c,k,q,parallel=4);await X.delta(counts,await P.counts());a,b=P.ident(n.json()),P.ident(z.json());assert await state(a,customer)==await state(b,customer);record('bebas-two-first-native-rust-four-parallel',kind=k,customer=customer,plate=plate,one_ticket_audit=True);initial=(await V.raw(b))['ticket']
     # A changed live eligibility flag must not rewrite an existing ticket's frozen rules.
     async with Session()as db:original_name=await db.scalar(text('SELECT nama FROM timbangan_jenis WHERE kode=:k'),{'k':k});await db.execute(text("UPDATE timbangan_jenis SET nama='Master berubah' WHERE kode=:k"),{'k':k});await db.commit()
     try:
      await second(c,a,True,True);dp,da=await second(c,b,True);assert await state(a,customer)==await state(b,customer)
      await second(c,a,False,True);fp,fa=await second(c,b,False);assert await state(a,customer)==await state(b,customer)
      final=await V.raw(b);t=final['ticket'];assert t['status_tiket']=='SELESAI'and len(final['audits'])==3 and not final['steps']and float(t['timbang1_kg'])==15000 and float(t['timbang2_kg'])==5000 and float(t['netto_timbangan_kg'])==10000
      assert all(t[f]==initial[f]for f in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','pelanggan_id','jasa','jasa_id','supplier_id','aturan_snapshot','kendaraan_id','nomor_polisi','nama_sopir'])
      counts,numbers=await P.counts(),await P.numbers()
      for stage,body,answer in [('first',q,z.json()),('draft',dp,da),('final',fp,fa)]:
       r=await post(c,k,body)if stage=='first'else await B.post(c,b,body);assert r.status_code==200 and r.json()==answer and await V.raw(b)==final and await P.counts()==counts,r.text
       r=await post(c,k,{**body,'berat_kg':'1234'})if stage=='first'else await B.post(c,b,{**body,'berat_kg':'1234'});assert r.status_code==409 and await V.raw(b)==final and await P.numbers()==numbers
      await rollback(b,k,q,z.json());assert await P.counts()==counts and await V.raw(b)==final
      record('bebas-two-full-loop-frozen-rule-owner-replay-rollback86',kind=k,customer=customer,plate=plate,transaction_audits=3,local_receipts=3,physical_first_preserved=True,final={f:t[f]for f in ['netto_timbangan_kg','jumlah_karung','total_tara_kg','berat_barang_kg','status_kontrol']})
     finally:
      async with Session()as db:await db.execute(text('UPDATE timbangan_jenis SET nama=:name WHERE kode=:k'),{'k':k,'name':original_name});await db.commit()
    for opts in [{'berat_kg':'123,4567','jumlah_karung':'3'},{'berat_kg':'0,0005'},{'tara_lain_kg':'1,2345','jumlah_karung':'0'}]:
     p,q=await payload(c,k,**opts),await payload(c,k,**opts);n=await first(c,k,p,True);z=await first(c,k,q);assert await state(P.ident(n.json()),1)==await state(P.ident(z.json()),1);record('bebas-two-first-rounding-parity',kind=k,input=opts)
    for opts in [{'berat_kg':'0'},{'berat_kg':'nan'},{'jumlah_karung':'1,5'},{'supplier_id':'9999'}]:
     p=await payload(c,k,**opts);counts,numbers=await P.counts(),await P.numbers();os.environ[FLAG]='0';n=await post(c,k,p);os.environ[FLAG]='1';z=await post(c,k,p);assert n.status_code==z.status_code==422 and await P.counts()==counts and await P.numbers()==numbers,(k,n.text,z.text);record('bebas-two-invalid-no-ticket-or-number',kind=k,input=opts)
    p,q=await payload(c,k),await payload(c,k);zs=await asyncio.gather(first(c,k,p),first(c,k,q));assert P.ident(zs[0].json())!=P.ident(zs[1].json());counts=await P.counts()
    for body,z in zip([p,q],zs):assert(await first(c,k,body)).json()==z.json()
    assert await P.counts()==counts;record('bebas-two-two-independent-intents-own-replays',kind=k)
   p=await payload(c,k);old=rr._KLIEN.post
   async def lost(*args,**kw):
    z=await old(*args,**kw)
    if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic Jasa first ACK lost')
    return z
   rr._KLIEN.post=lost
   try:z=await post(c,k,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=old
   counts,numbers=await P.counts(),await P.numbers();await first(c,k,p);assert await P.counts()==counts and await P.numbers()==numbers;record('bebas-two-first-ACK-lost-canonical-replay',kind=k)
  # Customer identity is not mutable by second-weigh form fields.
  k=KINDS[0];z=await first(c,k,await payload(c,k,1));id=P.ident(z.json());await second(c,id,False,pelanggan_id='2',supplier_id='1',jasa='false');await state(id,1);record('bebas-two-second-form-cannot-change-owner')
  # Shared MSK allocator and other first modes retain independent intent identities.
  from app.timbangan.transfer_ui.write.first import FLAG as TF
  from transfer_entry import payload as transfer_payload,post as transfer_post
  k=KINDS[0]
  jp,ip,ep,tp=await payload(c,k),await X.payload(c,'GABAH_KERING'),await X.payload(c,'MENIR_MASUK'),await transfer_payload(c)
  zs=await asyncio.gather(first(c,k,jp),X.post(c,'GABAH_KERING',ip),X.post(c,'MENIR_MASUK',ep),transfer_post(c,tp),P.post(c,await P.payload(c)));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs]
  ids=[P.ident(z.json())for z in zs]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(codes))==len(set(ids))==5;record('bebas-two-incoming-external-transfer-partai-concurrent-numbering',unique_tickets=5)
  assert await outside()==protected;record('bebas-two-no-stock-order-pf-receipt-master-effects',outside_tables=len(protected))
async def gates():
 from app.timbangan.jasa_timbang.write.first_two import proof
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);k=KINDS[0]
  for label in ['flag','capability','old86']:
   binary=os.environ['TERAFLOW_RUST_BIN'];caps=dict(rr._KEMAMPUAN);old=rr._KLIEN.post;calls=[]
   if label=='flag':os.environ[FLAG]='0'
   elif label=='capability':rr._KEMAMPUAN.pop('first_bebas_two_save_v1')
   else:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release86-reader');await rr.mulai();old=rr._KLIEN.post
   async def spy(*args,**kw):
    if args[0]==ENDPOINT:calls.append(args[0])
    return await old(*args,**kw)
   rr._KLIEN.post=spy
   try:z=await post(c,k,await payload(c,k));assert z.status_code==200 and z.headers.get('x-teraflow-bebas-two-first-writer')is None and not calls,z.text
   finally:
    rr._KLIEN.post=old;rr._KEMAMPUAN=caps;os.environ[FLAG]='1'
    if label=='old86':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
   record('bebas-two-native-before-dispatch',gate=label)
  cases=[('customer',"UPDATE pelanggan SET status='nonaktif'WHERE id=1","UPDATE pelanggan SET status='aktif'WHERE id=1",409),('kind',"UPDATE timbangan_jenis SET sumber_tara='TETAP' WHERE kode='BEBAS'","UPDATE timbangan_jenis SET sumber_tara='MANUAL' WHERE kode='BEBAS'",409),('vehicle',"UPDATE timbangan_kendaraan SET catatan='changed' WHERE id=920","UPDATE timbangan_kendaraan SET catatan='Armada sintetis tersimpan' WHERE id=920",409),('access',f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'",403)]
  for label,sql,restore,expected in cases:
   p=await payload(c,k);counts,numbers=await P.counts(),await P.numbers();old=rr._KLIEN.post
   async def stale(*args,**kw):
    if args[0]==ENDPOINT:
     async with Session()as db:await db.execute(text(sql));await db.commit()
    return await old(*args,**kw)
   rr._KLIEN.post=stale
   try:z=await post(c,k,p);assert z.status_code==expected and await P.counts()==counts and await P.numbers()==numbers,z.text
   finally:
    rr._KLIEN.post=old
    async with Session()as db:await db.execute(text(restore));await db.commit()
   await first(c,k,p);record('bebas-two-stale-master-access-no-receipt',kind=label,http=expected)
  p=await payload(c,k);counts=await P.counts();z=await post(c,k,p,**{'x-timbangan-akun':'102'});assert z.status_code==403 and await P.counts()==counts;record('bebas-two-wrong-queue-actor',http=403)
  old=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]==ENDPOINT:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await old(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,k,p);assert z.status_code==403 and await P.counts()==counts,z.text
  finally:rr._KLIEN.post=old
  record('bebas-two-foreign-company-rejected',http=403)
  for fault in ['cargo','audit']:
   p=await payload(c,k);counts,numbers=await P.counts(),await P.numbers();table='timbangan_muatan'if fault=='cargo'else'timbangan_audit'
   async with Session()as db:await db.execute(text("CREATE FUNCTION fixture_fail_jasa_first() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END $$"));await db.execute(text(f'CREATE TRIGGER fixture_fail_jasa_first BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_fail_jasa_first()'));await db.commit()
   try:z=await post(c,k,p);assert z.status_code==503 and await P.counts()==counts and await P.numbers()==numbers,z.text
   finally:
    async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_fail_jasa_first ON {table}'));await db.execute(text('DROP FUNCTION fixture_fail_jasa_first()'));await db.commit()
   await first(c,k,p);record('bebas-two-first-entire-unit-rollback',point=fault)
  # Old linked-order and invalid-owner fields never enter this new writer.
  calls=[];old=rr._KLIEN.post
  async def spy_boundary(*args,**kw):
   if args[0]==ENDPOINT:calls.append(args[0])
   return await old(*args,**kw)
  rr._KLIEN.post=spy_boundary
  try:
   for opts in [{'jasa_id':'910'},{'pelanggan_id':'2'},{'pihak_nama':'Nama bebas sintetis'},{'supplier_id':''},{'nomor_polisi':'W 999 UJ'},{'nama_sopir':'Sopir baru sintetis'}]:
    p=await payload(c,k,**opts);z=await post(c,k,p);assert not calls and z.headers.get('x-teraflow-bebas-two-first-writer')is None;record('bebas-two-linked-legacy-native-before-dispatch',input=opts,http=z.status_code)
   p=await payload(c,k);z=await c.post(path(k),data=p);assert z.status_code==303 and not calls;counts=await P.counts();z=await post(c,k,p);assert z.status_code==200 and not calls and(await P.counts())['timbangan_audit']==counts['timbangan_audit'];record('bebas-two-noqueue-native-original-replay')
  finally:rr._KLIEN.post=old
  await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1';p=await payload(c,k);counts,numbers=await P.counts(),await P.numbers()
  try:z=await post(c,k,p);assert z.status_code==409 and await P.counts()==counts and await P.numbers()==numbers,z.text
  finally:await rr.tutup();await rr.mulai()
  z=await first(c,k,p);counts=await P.counts();os.environ[FLAG]='0'
  try:assert(await post(c,k,p)).json()==z.json()and await P.counts()==counts
  finally:os.environ[FLAG]='1'
  record('bebas-two-backend-off-holds-new-replays-existing')
async def modes():
 from app.timbangan.jasa_timbang.write.first_two import proof
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);k='BEBAS';onceflag='TERAFLOW_RUST_SIMPAN_BEBAS_SEKALI'
  async def once(p,native=False):
   os.environ[onceflag]='0'if native else'1'
   try:z=await post(c,k,p)
   finally:os.environ[onceflag]='1'
   assert z.status_code==200 and(z.headers.get('x-teraflow-once-writer')=='laravel-rust')is(not native)and z.headers.get('x-teraflow-bebas-two-first-writer')is None,z.text
   return z
  p,q=await payload(c,k,nomor_polisi='',cara_timbang='SEKALI'),await payload(c,k,nomor_polisi='',cara_timbang='SEKALI');n=await once(p,True);z=await once(q);assert await state(P.ident(n.json()),1)==await state(P.ident(z.json()),1);record('existing-once-native-rust-regression-no-new-first-writer')
  for mode in ['once','two']:
   p=await payload(c,k,nomor_polisi='',cara_timbang='SEKALI'if mode=='once'else'DUA_KALI');z=await once(p)if mode=='once'else await first(c,k,p);id=P.ident(z.json());before=await V.raw(id);counts,numbers=await P.counts(),await P.numbers();r=await post(c,k,{**p,'cara_timbang':'DUA_KALI'if mode=='once'else'SEKALI'});assert r.status_code==409 and await V.raw(id)==before and await P.counts()==counts and await P.numbers()==numbers,r.text;record('same-key-mode-change-rejected',initial_mode=mode,http=409)
  # BBS once and two distinct forms share Native's allocator beyond 999.
  async with Session()as db:await db.execute(text("UPDATE timbangan_nomor SET n=999 WHERE awalan='BBS'"));await db.commit()
  a,b=await payload(c,k,nomor_polisi='',cara_timbang='SEKALI'),await payload(c,k,nomor_polisi='');zs=await asyncio.gather(once(a),first(c,k,b));ids=[P.ident(z.json())for z in zs]
  async with Session()as db:codes=list(await db.scalars(select(T.kode).where(T.id.in_(ids))))
  assert len(set(codes))==2 and any(s.endswith('-1000')for s in codes)and any(s.endswith('-1001')for s in codes);counts=await P.counts();assert(await once(a)).json()==zs[0].json()and(await first(c,k,b)).json()==zs[1].json()and await P.counts()==counts;record('once-two-concurrent-prefix-beyond999-own-replay',codes=codes)
  # Canonical first identity is not replaced by a different customer on retry.
  p=await payload(c,k,1);z=await first(c,k,p);id=P.ident(z.json());before=await V.raw(id);counts=await P.counts();r=await post(c,k,{**p,'supplier_id':'2'});assert r.status_code==409 and await V.raw(id)==before and await P.counts()==counts;record('two-first-same-key-customer-conflict',http=409)
  from app.timbangan import klien_produksi
  seen=[];old_request=klien_produksi._minta
  async def no_pf(*args,**kw):seen.append((args,kw));raise AssertionError('independent BEBAS must not call PadiFlow')
  klien_produksi._minta=no_pf
  try:
   for native in [True,False]:
    z=await first(c,k,await payload(c,k,2,nomor_polisi=''),native);id=P.ident(z.json());await second(c,id,True,native);await second(c,id,False,native);await state(id,2)
   assert not seen;record('two-first-full-native-rust-loop-no-pf-http')
  finally:klien_produksi._minta=old_request
  for mode in ['queued','plain']:
   p=await payload(c,k);old=rr._KLIEN.post;ran=False;counts=await P.counts()
   async def native_wins(*args,**kw):
    nonlocal ran
    if args[0]==ENDPOINT and not ran:
     ran=True;os.environ[FLAG]='0'
     try:r=await post(c,k,p)if mode=='queued'else await c.post(path(k),data=p);assert r.status_code==(200 if mode=='queued'else 303),r.text
     finally:os.environ[FLAG]='1'
     wire=kw['json']['payload'];plan=json.loads(wire);kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(wire.encode()).hexdigest()})
    return await old(*args,**kw)
   rr._KLIEN.post=native_wins
   try:r=await post(c,k,p);assert r.status_code==(200 if mode=='queued'else 409),r.text
   finally:rr._KLIEN.post=old
   after=await P.counts();assert after['timbangan_transaksi']==counts['timbangan_transaksi']+1 and after['timbangan_audit']==counts['timbangan_audit']+1;z=await post(c,k,p);assert z.status_code==200;last=await P.counts();assert last['timbangan_transaksi']==after['timbangan_transaksi']and last['timbangan_audit']==after['timbangan_audit'];record('two-first-native-wins-after-preflight',mode=mode)
  # Shared SQL modes for Incoming, Titipan and Transfer remain equivalent.
  from first_jasa_entry import payload as jp,post as js
  from transfer_entry import payload as tp,post as ts
  for family in ['incoming','jasa','transfer']:
   if family=='incoming':a,b=await X.payload(c,'GABAH_KERING'),await X.payload(c,'GABAH_KERING');flag='TERAFLOW_RUST_TIMBANG_PERTAMA_MASUK';send=lambda p:X.post(c,'GABAH_KERING',p)
   elif family=='jasa':a,b=await jp(c,'GABAH_KERING'),await jp(c,'GABAH_KERING');flag='TERAFLOW_RUST_TIMBANG_PERTAMA_JASA';send=lambda p:js(c,'GABAH_KERING',p)
   else:a,b=await tp(c),await tp(c);flag='TERAFLOW_RUST_TRANSFER_SIMPAN';send=lambda p:ts(c,p)
   os.environ[flag]='0';n=await send(a);os.environ[flag]='1';z=await send(b);assert n.status_code==z.status_code==200,(n.text,z.text);left,right=await A.state(P.ident(n.json())),await A.state(P.ident(z.json()));left['lintasan_transfer']=(await V.raw(P.ident(n.json())))['ticket']['lintasan_transfer'];right['lintasan_transfer']=(await V.raw(P.ident(z.json())))['ticket']['lintasan_transfer'];assert left==right,(family,left,right);record('shared-first-mode-regression',family=family)
async def prepare(page,origin,k,mode,customer,plate=True):
 from playwright.async_api import expect
 await page.goto(origin+'/timbangan/');await page.locator('a[href="'+path(k)+'"]').first.click();await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0);await page.locator('[name="cara_timbang"][value="DUA_KALI"]').check();await expect(page.locator('[name="cara_timbang"][value="DUA_KALI"]')).to_be_checked()
 for d in await page.locator('form[data-simpan-luring] details').all():
  if not await d.get_attribute('open'):await d.locator('summary').first.click()
 if mode=='react':await page.locator('#inbound-supplier').fill('Pemilik sintetis '+str(customer));await page.locator('#inbound-suppliers').get_by_role('option',name='Pemilik sintetis '+str(customer),exact=False).click()
 else:await page.locator('select[name="supplier_id"]').select_option(str(customer))
 if await page.locator('select[name="jasa_id"]').count():await page.locator('select[name="jasa_id"]').select_option('')
 for name,value in [('berat_kg','15000'),('nomor_polisi','W 123 UJ'if plate else''),('nama_sopir','Sopir sintetis'),('jumlah_karung','200'),('tara_lain_kg','1,25'),('waktu',X.STAMP),('catatan','Catatan sintetis')]:await page.locator('[name="'+name+'"]').fill(value)
 return await page.locator('[name="kunci"]').input_value()
async def finish_ui(page,origin,id,mode,customer):
 from playwright.async_api import expect
 await X.check_open(page,origin,id);await page.locator(f'a[href="/timbangan/tiket/{id}"]').click();initial=(await V.raw(id))['ticket']
 for temporary in [True,False]:
  await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true");await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator('#root')).to_have_count(1 if mode=='react'else 0)
  for d in await page.locator('form[data-simpan-luring] details').all():
   if not await d.get_attribute('open'):await d.locator('summary').first.click()
  for name,value in [('berat_kg','5100'if temporary else'5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('waktu',X.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
  key=await page.locator('[name="kunci"]').input_value()
  async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="'+('sementara'if temporary else'selesai')+'"]').click()
  z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'and P.ident(answer)==id;await page.wait_for_url('**/timbangan/'+('tiket/'if temporary else'transaksi/')+str(id)+'?ok=*')
  raw=await V.raw(id);assert raw['ticket']['status_tiket']==('TERBUKA'if temporary else'SELESAI')and len(raw['audits'])==(2 if temporary else 3)
 raw=await V.raw(id);assert all(raw['ticket'][k]==initial[k]for k in ['id','kode','kunci_kiriman','timbang1_kg','timbang1_waktu','pelanggan_id','jasa','jasa_id','supplier_id','tara_lain_kg','aturan_snapshot','kendaraan_id']);await state(id,customer)
 await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();assert 'Pemilik sintetis '+str(customer)in await page.locator('body').inner_text();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
async def context(browser,origin,width):
 ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());return ctx
async def browser():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for k in KINDS:
     for mode,width,plate in [(m,w,p)for m,w in [('native',390),('react',390),('native',1280),('react',1280)]for p in [True,False]]:
      index+=1
      if index<=int(os.getenv('UI_SKIP','0')):continue
      customer=1 if width==390 else 2;os.environ['TERAFLOW_REACT_JASA_TIMBANG']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1';ctx=await context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=k+'-'+mode+'-'+str(width)+'-'+str(plate)
      try:
       key=await prepare(page,origin,k,mode,customer,plate);await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True)
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-bebas-two-first-writer')=='laravel-rust';id=P.ident(answer);await finish_ui(page,origin,id,mode,customer);await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True);assert not errors,errors;record('bebas-two-operator-home-first-draft-finish-detail-history',kind=k,mode=mode,width=width,customer=customer,ticket=id,audits=3)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:await ctx.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 for k,mode,width,customer in [(KINDS[0],'native',390,1),(KINDS[-1],'react',1280,2)]:
  os.environ['TERAFLOW_REACT_JASA_TIMBANG']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/('old86-'+mode+'.log')).open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_two_first_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release86-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='890f862c2aecd50a4fd1638cc3ba274ba1deeac2';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact86 server did not start')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     key=await prepare(page,origin,k,mode,customer);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await P.counts();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type="submit"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await P.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-bebas-two-first-writer')=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc;await X.delta(before,await P.counts());await page.screenshot(path=str(OUT/('cutover86-'+mode+'.png')),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),mode,customer);record('bebas-two-exact86-first-queue-same-tab-cutover-full-loop',mode=mode,width=width,customer=customer,same_origin_document_key=True)
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()
 os.environ['TERAFLOW_REACT_JASA_TIMBANG']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1';os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1'
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());old=rr._KLIEN.post;k=KINDS[0]
   try:
    key=await prepare(page,origin,k,'react',1);before=await P.counts()
    async def lost(*args,**kw):
     z=await old(*args,**kw)
     if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic mobile Jasa first ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    assert(await pending.value).status==503;rr._KLIEN.post=old;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();await X.delta(before,await P.counts());counts=await P.counts()
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+path(k))as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    assert(await pending.value).status==200 and await P.counts()==counts;answer=await E.saved_answer(key);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),'react',1);await page.screenshot(path=str(OUT/'mobile-ACK-recovered.png'),full_page=True);record('bebas-two-mobile-first-ACK-loss-retry-full-loop',width=390,one_ticket=True)
   finally:rr._KLIEN.post=old;await ctx.close();await b.close()
async def main():
 try:
  await X.seed()
  from hmu_core import Warehouse,Silo,PenempatanGudang
  async with Session()as db:
   db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang tujuan sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.flush();db.add(Silo(id=3,warehouse_id=2,nama_silo='Silo sintetis',kapasitas_ton=100,status='kosong',jenis_isi='pk',aktif=True));await db.commit()
  if C==41 and os.getenv('API_RESUME'):results.extend(json.loads((ROOT/'evidence/reused-api41.json').read_text())['cases'])
  await rr.mulai();assert rr._KEMAMPUAN.get('first_bebas_two_save_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='modes':await modes()
  elif phase=='gates':await gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
