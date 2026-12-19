"""Rust plain byproducts and confirmed/new identities on the Native98 receipt floor."""
import os,sys,asyncio,json,uuid,hashlib,inspect
from pathlib import Path
import httpx
from sqlalchemy import text
import external_plain_entry as V
R,F,B,A,P,N,E=V.R,V.F,V.B,V.A,V.P,V.N,V.E
ROOT,OUT,C,KINDS=V.ROOT,V.OUT,V.C,V.KINDS
FLAG='TERAFLOW_RUST_PLAIN_EXTERNAL_INCOMING'
BINARY=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()
results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,binary_sha256=BINARY,production=False),indent=2))
async def receipt(key):return await R.receipt(key)
async def send(c,p,id=None,k=KINDS[0]):return await V.send(c,p,id,k)
async def new(c,k=KINDS[0],**kw):
 p=await F.payload(c,k,**kw);z=await send(c,p,k=k);return R.V.ident(z),p,z
async def rollback(id,path,p,answer,**extra):
 file=ROOT/'tools'/f'external-rust-rollback-{C}.json';file.write_text(json.dumps(dict(id=id,path=path,payload=p,answer=answer,**extra)))
 try:
  proc=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_plain_rust_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(file),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release98-reader')},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);out,_=await proc.communicate();assert proc.returncode==0,out.decode()
 finally:file.unlink(missing_ok=True)
async def protected():
 s=await B.untouched_tables()
 for name in ['timbangan_sopir','timbangan_kendaraan','timbangan_nomor','setelan_pabrik']:s.pop(name,None)
 return s
async def normalized(id):
 s=await B.snapshot(id)
 for key in ['nama_sopir','nomor_polisi','kendaraan_id']:s['process']['metadata_domain'].pop(key,None)
 return s
async def plain(c,p,id=None,**kw):return await R.V.plain(c,p,id,kind=KINDS[0])
async def draft_body(c,id):return await V.body(c,id)
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for k in KINDS:
   catalog=await E.catalog(k)
   for shape in ['karung','curah']:
    await E.set_catalog(k,json.dumps({**json.loads(catalog),'bentuk':shape}));outside=await protected()
    p,q=await E.payload(c,k,shape),await E.payload(c,k,shape)
    os.environ[FLAG]='0';x=await send(c,p,k=k);left=R.V.ident(x);assert x.headers.get('x-teraflow-first-incoming-writer')is None
    os.environ[FLAG]='1';x=await send(c,q,k=k);right=R.V.ident(x);assert x.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust'
    assert await B.snapshot(left)==await B.snapshot(right);saved=[(F.path(k),q,await receipt(q['kunci']))]
    await E.set_catalog(k,json.dumps({**json.loads(catalog),'nama':'Katalog diedit sesudah timbang','aktif':False,'bentuk':'curah'if shape=='karung'else'karung'}))
    for action in ['sementara','selesai']:
     p,q=await V.body(c,left,shape,action),await V.body(c,right,shape,action)
     os.environ[FLAG]='0';await send(c,p,left);os.environ[FLAG]='1';z=await send(c,q,right)
     assert z.headers.get('x-teraflow-second-writer')=='laravel-rust'
     if action=='sementara':assert z.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust'
     assert await B.snapshot(left)==await B.snapshot(right);saved.append((f'/timbangan/tiket/{right}',q,await receipt(q['kunci'])))
    s=await B.snapshot(right);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1 and s['timbang1_kg']=='15000.0'
    before=await A.counts()
    for path,p,answer in saved:
     z=await c.post(path,data=p);assert z.status_code==303 and R.same_location(z.headers['location'],answer['tujuan'])and await A.counts()==before
     if k==KINDS[0]and shape=='karung':await rollback(right,path,p,answer);assert await A.counts()==before
    await E.set_catalog(k,json.dumps({**json.loads(catalog),'bentuk':shape}));assert await protected()==outside
    record('external-five-kinds-two-shapes-native98-rust-whole-loop',kind=k,shape=shape,stage_audits=[1,1,1],snapshot_frozen=True,receipt_replay=True)
   await E.set_catalog(k,catalog)
  # New vehicle/driver and confirmed alias use the existing transaction descriptors.
  for index,k in enumerate(KINDS):
   for mode in ['new','alias']:
    outside=await protected();shape=json.loads(await E.catalog(k))['bentuk']
    native_opts={'nomor_polisi':f'W {600+index} NA','nama_sopir':f'Sopir baru Native {C} {index}'}if mode=='new'else{'nama_sopir':'Alias sintetis'}
    rust_opts={'nomor_polisi':f'W {700+index} RS','nama_sopir':f'Sopir baru Rust {C} {index}'}if mode=='new'else{'nama_sopir':'Alias sintetis'}
    a,b=await E.payload(c,k,shape,**native_opts),await E.payload(c,k,shape,**rust_opts)
    os.environ[FLAG]='0';left=R.V.ident(await send(c,a,k=k));os.environ[FLAG]='1'
    async with B.Session()as db:drivers=await db.scalar(text('SELECT count(*) FROM timbangan_sopir'));vehicles=await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'));aliases=await db.scalar(text('SELECT count(*) FROM timbangan_sopir_alias'))
    z=await send(c,b,k=k);assert z.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust';right=R.V.ident(z)
    async with B.Session()as db:
     t=await db.get(B.TimbanganTransaksi,right)
     assert t.nama_sopir==('Sopir sintetis'if mode=='alias'else rust_opts['nama_sopir'])
     assert await db.scalar(text('SELECT count(*) FROM timbangan_sopir'))==drivers+(mode=='new')
     assert await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'))==vehicles+(mode=='new')
     assert await db.scalar(text('SELECT count(*) FROM timbangan_sopir_alias'))==aliases
    for action in ['sementara','selesai']:
     p,q=await V.body(c,left,shape,action),await V.body(c,right,shape,action)
     os.environ[FLAG]='0';await send(c,p,left);os.environ[FLAG]='1';await send(c,q,right)
    assert await normalized(left)==await normalized(right)and await protected()==outside
    before=await A.counts();assert R.V.ident(await send(c,b,k=k))==right and await A.counts()==before
    record('all-external-kinds-new-identities-or-confirmed-alias-entire-loop',kind=k,mode=mode,one_registration=True,no_alias_writes=True)
  # Same intent deduplicates; two legitimate first forms never collapse into one.
  p,q=await F.payload(c,KINDS[0]),await F.payload(c,KINDS[0]);before=await A.counts();zs=await asyncio.gather(*(send(c,p)for _ in range(4)));id=R.V.ident(zs[0]);after=await A.counts()
  assert len({R.V.ident(z)for z in zs})==1 and all(after[n]==before[n]+1 for n in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
  other=R.V.ident(await send(c,q));before=await A.counts();assert other!=id and R.V.ident(await send(c,p))==id and R.V.ident(await send(c,q))==other and await A.counts()==before
  assert(await R.V.plain(c,{**p,'berat_kg':'14000'},kind=KINDS[0])).status_code==409
  record('external-first-parallel-two-distinct-forms',parallel=4,two_numbers=True,no_third_ticket=True)
  p=await V.body(c,id);await asyncio.gather(*(send(c,p,id)for _ in range(4)));s=await B.snapshot(id);assert s['audits'].count('SIMPAN_SEMENTARA')==1
  assert(await R.V.plain(c,{**p,'berat_kg':'5100'},id)).status_code==409 and await B.snapshot(id)==s
  await send(c,await V.body(c,id),id);assert(await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==2
  record('external-draft-parallel-distinct-new-intent',parallel=4)
  # Concurrent independent intents can share one genuine master without sharing tickets.
  opts={'nomor_polisi':'W 989 PP','nama_sopir':'Sopir paralel sintetis '+str(C)}
  p,q=await F.payload(c,KINDS[0],**opts),await F.payload(c,KINDS[0],**opts)
  async with B.Session()as db:d=await db.scalar(text('SELECT count(*) FROM timbangan_sopir'));v=await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'))
  zs=await asyncio.gather(send(c,p),send(c,q));assert len({R.V.ident(z)for z in zs})==2 and all(z.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust'for z in zs)
  async with B.Session()as db:assert await db.scalar(text('SELECT count(*) FROM timbangan_sopir'))==d+1 and await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'))==v+1
  before=await A.counts();await send(c,p);await send(c,q);assert await A.counts()==before
  record('external-two-new-identity-intents-share-master-not-ticket')
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0],nomor_polisi='W 987 AK',nama_sopir='Sopir ACK sintetis '+str(C))if id is None else await V.body(c,id)
   post=B.rr._KLIEN.post;native_first=B.service._simpan_timbang_pertama_native;native_second=B.service._simpan_timbang_kedua_native
   async def forbidden(*a,**kw):raise AssertionError('Native forbidden after Rust dispatch')
   async def lost(*a,**kw):
    z=await post(*a,**kw);assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed external Rust ACK lost')
   B.rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbidden;B.service._simpan_timbang_kedua_native=forbidden
   try:z=await R.V.plain(c,p,id,kind=KINDS[0]);assert z.status_code==503 and p['kunci']in z.text
   finally:B.rr._KLIEN.post=post;B.service._simpan_timbang_pertama_native=native_first;B.service._simpan_timbang_kedua_native=native_second
   before=await A.counts();await send(c,p,id);assert await A.counts()==before
   record('external-rust-ACK-loss-no-native-fallback',stage=stage)
  # Audit failure rolls back new masters, official number, ticket, cargo and receipt.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0],nomor_polisi='W 986 RB',nama_sopir='Sopir rollback sintetis '+str(C))if id is None else await V.body(c,id);before=await A.counts();numbers=await P.numbers()
   async with B.Session()as db:
    drivers=await db.scalar(text('SELECT count(*) FROM timbangan_sopir'));vehicles=await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'));action='SIMPAN_TIMBANG_1'if id is None else'SIMPAN_SEMENTARA'
    await db.execute(text("CREATE FUNCTION fixture_external_rust_fail()RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='"+action+"' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_external_rust_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_external_rust_fail()'));await db.commit()
   try:
    z=await R.V.plain(c,p,id,kind=KINDS[0]);assert z.status_code==503 and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
    async with B.Session()as db:assert await db.scalar(text('SELECT count(*) FROM timbangan_sopir'))==drivers and await db.scalar(text('SELECT count(*) FROM timbangan_kendaraan'))==vehicles
   finally:
    async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_external_rust_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_external_rust_fail()'));await db.commit()
   await send(c,p,id);record('external-rust-atomic-master-ticket-audit-receipt-rollback',stage=stage)
  p=await F.payload(c,KINDS[0]);await rollback(None,F.path(KINDS[0]),p,None,new_intent=True);id=P.ident(await receipt(p['kunci']));before=await A.counts();assert R.V.ident(await send(c,p))==id and await A.counts()==before
  p=await V.body(c,id);await rollback(id,f'/timbangan/tiket/{id}',p,None,new_intent=True);before=await A.counts();await send(c,p,id);assert await A.counts()==before
  record('exact98-new-native-first-and-draft-read-by-rust')
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0])if id is None else await V.body(c,id);p['berat_kg']='-1';before=await A.counts();z=await R.V.plain(c,p,id,kind=KINDS[0]);assert z.status_code==303 and 'err='in z.headers['location']and await A.counts()==before
   p['berat_kg']='15000'if id is None else'5000';await send(c,p,id);record('external-invalid-corrected-same-key-html-compatible',stage=stage)
  for mode in ['stored','new']:
   p=await F.payload(c,KINDS[0],**({'nama_sopir':'Sopir antrean lama '+str(C),'nomor_polisi':'W 985 QU'}if mode=='new'else{}));z=await F.post(c,KINDS[0],p);assert z.status_code==200 and z.headers.get('x-teraflow-plain-external-incoming-writer')is None
   assert(z.headers.get('x-teraflow-first-incoming-writer')=='laravel-rust')is(mode=='stored')
   id=P.ident(z.json());p=await V.body(c,id);z=await B.post(c,id,p);assert z.status_code==200
   record('existing-external-queued-transport-and-identity-boundary',mode=mode)
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if os.getenv('GATE_RESUME')!='actor':
   if os.getenv('GATE_GROUP','all')!='rest':
    # Missing capability/flag/actual96 sidecar selects the proven Native floor before RPC.
    for stage in ['first','draft']:
     if os.getenv('GATE_SKIP_FIRST')=='1'and stage=='first':continue
     id=None if stage=='first'else(await new(c))[0]
     for gate in ['flag','capability','old98']:
      p=await F.payload(c,KINDS[0])if id is None else await draft_body(c,id);caps=dict(B.rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN']
      if gate=='flag':os.environ[FLAG]='0'
      elif gate=='capability':B.rr._KEMAMPUAN.pop('first_regular_plain_external_v1'if stage=='first'else'second_regular_plain_external_draft_v1',None)
      else:await B.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release98-reader');await B.rr.mulai()
      old=B.rr._KLIEN.post;calls=[]
      async def forbid(*a,**kw):calls.append(a[0]);raise AssertionError('Native selection must happen before RPC')
      B.rr._KLIEN.post=forbid
      try:
       z=await send(c,p,id);assert not calls and z.headers.get('x-teraflow-plain-incoming-writer')is None and z.headers.get('x-teraflow-native-plain-receipt')=='v1'
       if id is None:assert(await B.snapshot(R.V.ident(z)))['audits'].count('SIMPAN_TIMBANG_1')==1
      finally:
       B.rr._KLIEN.post=old;os.environ[FLAG]='1'
       if gate=='old98':await B.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await B.rr.mulai()
       else:B.rr._KEMAMPUAN=caps
      record('new-source-native98-selection-before-dispatch',stage=stage,gate=gate)
    # Backend flags are independent processes. A prepared request is rejected, never retried Native.
    for backend_flag in [FLAG,'TERAFLOW_NATIVE_PLAIN_RECEIPT','TERAFLOW_NATIVE_PLAIN_EXTERNAL_RECEIPT']:
     id=(await new(c))[0];p=await F.payload(c,KINDS[0]);draft=await draft_body(c,id)
     await B.rr.tutup();os.environ[backend_flag]='0';await B.rr.mulai();os.environ[backend_flag]='1'
     try:
      for body,target in [(p,None),(draft,id)]:
       before=await A.counts();z=await plain(c,body,target);assert z.status_code==409 and await A.counts()==before and await receipt(body['kunci'])is None,z.text[:300]
       record('independent-backend-flag-holds-new-plain',flag=backend_flag,stage='first'if target is None else'draft',http=409)
     finally:await B.rr.tutup();os.environ[backend_flag]='1';await B.rr.mulai()
   if os.getenv('GATE_GROUP')=='preflight':return
   # Reservation committed empty after preflight is not owned by this new request.
   for stage in ['first','draft']:
    id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0])if id is None else await draft_body(c,id);old=B.rr._KLIEN.post;baseline={}
    async def pending(*a,**kw):
     plan=json.loads(kw['json']['payload'])
     async with B.Session()as db:db.add(B.TimbanganKiriman(kunci=plan['key'],akun_id=101,jalur=plan['path'],sidik=plan['fingerprint']));await db.commit()
     baseline.update(await A.counts());return await old(*a,**kw)
    B.rr._KLIEN.post=pending
    try:z=await plain(c,p,id);assert z.status_code==503 and await A.counts()==baseline and await receipt(p['kunci'])is None
    finally:B.rr._KLIEN.post=old
    record('pending-reservation-after-preflight-held-no-write',stage=stage,http=503)
   # Genuine first/draft receipts remain replayable under the gateway rollback flag.
   id,p,z=await new(c);body=await draft_body(c,id);await send(c,body,id);before=await A.counts();os.environ[FLAG]='0'
   try:
    assert R.V.ident(await send(c,p))==id and R.V.ident(await send(c,body,id))==id and await A.counts()==before
    fresh=await draft_body(c,id);assert(await send(c,fresh,id)).headers.get('x-teraflow-plain-incoming-writer')is None
   finally:os.environ[FLAG]='1'
   record('gateway-flag-rollback96-replay-and-new-draft-native')
  # A fresh actor may weigh the second stage; another actor cannot replay the first key.
  id,p,z=await new(c);before=await A.counts()
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));assert(await plain(admin,p)).status_code==403 and await A.counts()==before
   body=await draft_body(admin,id);z=await send(admin,body,id);assert z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
  async with B.Session()as db:
   t=await db.get(B.TimbanganTransaksi,id);r=await db.get(B.TimbanganKiriman,body['kunci']);assert t.dibuat_oleh_id==101 and t.timbang1_petugas_id==101 and t.timbang2_petugas_id==102 and r.akun_id==102
  record('fresh-second-actor-and-owned-first-receipt')
  # Stale data after preparation is rejected atomically by Rust.
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0])if id is None else await draft_body(c,id);old=B.rr._KLIEN.post
   async def stale(*a,**kw):
    async with B.Session()as db:
     await db.execute(text("UPDATE suppliers SET status='nonaktif' WHERE id=1")if id is None else text("UPDATE timbangan_transaksi SET status_transaksi='VOID',updated_at=now() WHERE id=:id"),{}if id is None else{'id':id});await db.commit()
    return await old(*a,**kw)
   B.rr._KLIEN.post=stale;before=await A.counts()
   try:z=await plain(c,p,id);assert z.status_code in(403,409)and await A.counts()==before and await receipt(p['kunci'])is None
   finally:
    B.rr._KLIEN.post=old
    async with B.Session()as db:
     await db.execute(text("UPDATE suppliers SET status='aktif' WHERE id=1")if id is None else text("UPDATE timbangan_transaksi SET status_transaksi='AKTIF' WHERE id=:id"),{}if id is None else{'id':id});await db.commit()
   record('master-or-ticket-stale-after-preparation',stage=stage,http=z.status_code)
  # Plain Native96 legacy hold is preserved for an unreceipted old committed draft.
  id,_,_=await new(c);p=await draft_body(c,id);p.pop('native_receipt_proof',None)
  async with B.Session()as db:
   actor=await db.get(B.TimbanganAkun,101);t=await db.get(B.TimbanganTransaksi,id)
   await B.service._simpan_timbang_kedua_native(db,akun=actor,kode=t.kode,berat_kg=5000,selesaikan=False)
  before=await A.counts();z=await plain(c,p,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'not in z.text and await A.counts()==before and await receipt(p['kunci'])is None
  record('legacy-unknown-ACK-hold-retained-no-fake-receipt')
  # Missing/noncanonical key stays in the established legacy writer.
  for key in ['', 'legacy-'+uuid.uuid4().hex[:20]]:
   p=await F.payload(c,KINDS[0]);p['kunci']=key;z=await send(c,p);assert z.headers.get('x-teraflow-plain-incoming-writer')is None and await receipt(key)is None
  record('no-uuid-legacy-not-coerced-or-deduplicated')
  # A browser snapshot changed before submit is held; proof must not be bypassed.
  id,_,_=await new(c);a,b=await draft_body(c,id),await draft_body(c,id);await send(c,a,id);before=await A.counts();z=await plain(c,b,id)
  assert z.status_code==409 and await A.counts()==before and await receipt(b['kunci'])is None
  record('stale-native-form-version-held-before-dispatch',http=409)
  # Server timezone cannot change the meaning of the Native form proof.
  dbname=__import__('urllib.parse',fromlist=['urlsplit']).urlsplit(os.environ['DATABASE_URL']).path[1:];assert dbname.replace('_','').isalnum()
  import asyncpg
  owner=await asyncpg.connect(os.environ['DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://'))
  try:
   await owner.execute('ALTER DATABASE "'+dbname+'" SET timezone TO \'Asia/Jakarta\'');await B.engine.dispose()
   id,_,_=await new(c);p=await draft_body(c,id);z=await send(c,p,id);assert z.headers.get('x-teraflow-plain-incoming-writer')=='laravel-rust'
  finally:
   await owner.execute('ALTER DATABASE "'+dbname+'" RESET timezone');await owner.close();await B.engine.dispose()
  record('native-form-version-valid-with-non-UTC-database-timezone')
  # The link can appear after gateway preparation. The DAO repeats the read under ticket lock.
  id,_,_=await new(c);source,_,_=await new(c);p=await draft_body(c,id);old=B.rr._KLIEN.post
  async def link(*a,**kw):
   async with B.Session()as db:
    await db.execute(text("INSERT INTO retur_supplier(kode,penerimaan_tiket_id,supplier_id,timbangan_transaksi_id,status,alasan,sumber,kunci,sidik,input_by,waktu) VALUES(:code,:source,1,:id,'diajukan','Fixture sintetis','{}'::json,:key,repeat('a',64),1,now())"),{'code':'RS-FIX-'+uuid.uuid4().hex[:20],'source':id,'id':source,'key':str(uuid.uuid4())});await db.commit()
   return await old(*a,**kw)
  before=await A.counts();B.rr._KLIEN.post=link
  try:z=await plain(c,p,id);assert z.status_code==409 and await A.counts()==before and await receipt(p['kunci'])is None
  finally:B.rr._KLIEN.post=old
  fresh=await draft_body(c,id);z=await send(c,fresh,id);assert z.headers.get('x-teraflow-plain-incoming-writer')is None and await receipt(fresh['kunci'])is None
  record('link-race-stale409-then-existing-linked-native-selection',no_new_receipt=True)


  # A confirmed alias changing after preparation cannot silently select another identity.
  async with B.Session()as db:await db.execute(text("INSERT INTO timbangan_sopir(id,nama,kunci_nama)VALUES(911,'Sopir lain sintetis','sopir lain sintetis')"));await db.commit()
  p=await F.payload(c,KINDS[0],nama_sopir='Alias sintetis');old=B.rr._KLIEN.post;before=await A.counts()
  async def alias_stale(*a,**kw):
   async with B.Session()as db:await db.execute(text("UPDATE timbangan_sopir_alias SET sopir_id=911 WHERE kunci_nama='alias sintetis'"));await db.commit()
   return await old(*a,**kw)
  B.rr._KLIEN.post=alias_stale
  try:
   z=await plain(c,p);assert z.status_code==409 and await A.counts()==before and await receipt(p['kunci'])is None
  finally:
   B.rr._KLIEN.post=old
   async with B.Session()as db:await db.execute(text("UPDATE timbangan_sopir_alias SET sopir_id=910 WHERE kunci_nama='alias sintetis'"));await db.commit()
  record('external-confirmed-alias-changes-after-plan-held',http=409)
async def access():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for stage in ['first','draft']:
   id=None if stage=='first'else(await new(c))[0];p=await F.payload(c,KINDS[0])if id is None else await draft_body(c,id);before=await A.counts();numbers=await P.numbers()
   token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={B.security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as foreign:
    foreign.cookies.set(B.security.NAMA_COOKIE,token);z=await plain(foreign,p,id)
   assert z.status_code in(303,403)and 'ok='not in z.headers.get('location','')and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
   record('plain-foreign-company-cookie-rejected-no-write',stage=stage,http=z.status_code)
   old=B.rr._KLIEN.post
   async def revoked(*a,**kw):
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
    return await old(*a,**kw)
   B.rr._KLIEN.post=revoked
   try:
    z=await plain(c,p,id);assert z.status_code==403 and await A.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
   finally:
    B.rr._KLIEN.post=old
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   record('plain-access-revoked-after-plan-rejected-by-rust',stage=stage,http=403)


async def browser():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width,lost_stage in [(390,'first'),(1280,'draft')]:
     k=KINDS[0]if width==390 else KINDS[1]
     shape='karung'if width==390 else'curah'
     ctx=await browser.new_context(viewport={'width':width,'height':844},java_script_enabled=False)
     await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
     await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
     original=B.rr._KLIEN.post
     async def lost(*a,**kw):
      z=await original(*a,**kw);assert z.status_code==200;raise httpx.ReadTimeout('synthetic committed Rust browser ACK lost')
     try:
      await page.goto(origin+F.path(k)+'?mode=native')
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      await page.locator('select[name=supplier_id]').select_option('1')
      for n,v in [('berat_kg','15000'),('nomor_polisi','W 875 BR'if width==390 else'W 123 UJ'),('nama_sopir','Sopir baru browser '+str(C)if width==390 else'Alias sintetis'),('jumlah_karung','200'),('tara_per_karung_kg','0.25'),('berat_acuan_kg','9900')]:
       if shape=='curah'and n in ('jumlah_karung','tara_per_karung_kg','berat_acuan_kg'):continue
       await page.locator('[name="'+n+'"]').fill(v)
      firstkey=await page.locator('[name=kunci]').input_value()
      if lost_stage=='first':B.rr._KLIEN.post=lost
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+F.path(k))as pending:await page.locator('form[data-simpan-luring] button[type=submit]').click()
      z=await pending.value
      if lost_stage=='first':
       assert z.status==503;await page.wait_for_load_state('networkidle');await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==firstkey
       await page.screenshot(path=str(OUT/f'{width}-first-ambiguous.png'),full_page=True);counts=await A.counts();B.rr._KLIEN.post=original
       await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await A.counts()==counts
      else:assert z.status==303 and z.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust'
      await page.wait_for_url('**/timbangan/transaksi/**');await page.wait_for_load_state('networkidle');id=P.ident(await receipt(firstkey))
      await page.goto(origin+f'/timbangan/tiket/{id}?mode=native');await page.wait_for_load_state('networkidle')
      await page.locator('[name=berat_kg]').fill('5000');key=await page.locator('[name=kunci]').input_value();assert await page.locator('[name=native_receipt_proof]').count()==1
      if lost_stage=='draft':B.rr._KLIEN.post=lost
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value=sementara]').click()
      z=await pending.value
      if lost_stage=='draft':
       assert z.status==503;await page.wait_for_load_state('networkidle');await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==key
       await page.screenshot(path=str(OUT/f'{width}-draft-ambiguous.png'),full_page=True);counts=await A.counts();B.rr._KLIEN.post=original
       await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await A.counts()==counts
      else:assert z.status==303 and z.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust'
      await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle')
      fallback=page.locator('noscript a')
      if await fallback.count():await fallback.first.click();await page.wait_for_load_state('networkidle')
      await expect(page.locator('form[data-simpan-luring]')).to_be_visible()
      await page.screenshot(path=str(OUT/f'{width}-draft-still-one-ticket.png'),full_page=True)
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value=selesai]').click()
      z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-second-writer')=='laravel-rust'
      await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle')
      s=await B.snapshot(id)
      async with B.Session()as db:
       t=await db.get(B.TimbanganTransaksi,id);assert t.nama_sopir==('Sopir baru browser '+str(C)if width==390 else'Sopir sintetis')
      assert s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1
      assert s['status_tiket']=='SELESAI'and s['timbang1_kg']=='15000.0'and s['timbang2_kg']=='5000.0'
      await page.screenshot(path=str(OUT/f'{width}-finished-detail.png'),full_page=True)
      await page.goto(origin+'/timbangan/transaksi?mode=native');await expect(page.locator(f'a[href^="/timbangan/transaksi/{id}"]').first).to_be_visible()
      await page.screenshot(path=str(OUT/f'{width}-history.png'),full_page=True)
      record('external-nojs-new-identity-alias-Rust-ACK-full-loop',width=width,kind=k,shape=shape,identity='new'if width==390 else'alias',lost_stage=lost_stage,stage_audits=[1,1,1],same_ticket=True)
     except Exception:
      await page.screenshot(path=str(OUT/f'{width}-failure.png'),full_page=True);(OUT/f'{width}-failure.html').write_text(await page.content());raise
     finally:B.rr._KLIEN.post=original;await ctx.close()
   finally:await browser.close()

async def queue_recovery():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 for stage,mode,width in [('first','native',390),('draft','react',1280)]:
  os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1'if mode=='react'else'0'
  os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old98-{stage}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_plain_rust_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release98-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='8c8b72e0fb473ef2c8a1aa2a3bc1071e5efd5709';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact98 server not ready')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=await b.new_context(viewport={'width':width,'height':844})
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     if stage=='first':
      key=await F.prepare(page,origin,KINDS[0],mode);postpath=F.path(KINDS[0]);button=page.locator('form[data-simpan-luring] button[type=submit]')
     else:
      async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
       A.auth(c);p=await F.payload(c,KINDS[0]);z=await F.post(c,KINDS[0],p);assert z.status_code==200;id=P.ident(z.json())
      await page.goto(origin+f'/timbangan/tiket/{id}');await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      for name,value in [('berat_kg','5000'),('jumlah_karung','200'),('berat_acuan_kg','9900'),('waktu',F.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
      key=await page.locator('[name=kunci]').input_value();postpath=f'/timbangan/tiket/{id}';button=page.locator('button[value=sementara]')
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await A.counts();await ctx.set_offline(True);await button.click()
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
     assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await A.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+postpath)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-native-plain-receipt')is None
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
     assert await page.evaluate('window.__fixtureDocument')==doc
     answer=await receipt(key);id=P.ident(answer);counts=await A.counts()
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
      A.auth(c);body=(await page.evaluate('window.timbanganLuring.antrean()'))[0] # scrubbed sent item has no payload; original server receipt is authoritative
      assert (await c.get(f'/timbangan/transaksi/{id}?mode=native')).status_code==200
     assert await A.counts()==counts
     await page.screenshot(path=str(OUT/f'cutover98-{stage}-{width}.png'),full_page=True)
     await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     if stage=='first':
      await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await page.goto(origin+f'/timbangan/tiket/{id}')
     else:await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=*')
     await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
     for d in await page.locator('form[data-simpan-luring] details').all():
      if not await d.get_attribute('open'):await d.locator('summary').first.click()
     for name,value in [('berat_kg','5000'),('jumlah_karung','200'),('berat_acuan_kg','9900'),('waktu',F.STAMP)]:await page.locator('[name="'+name+'"]').fill(value)
     await page.locator('button[value=selesai]').click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*')
     s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_TIMBANG_2')==1
     record('exact98-offline-queue-same-document-cutover',stage=stage,mode=mode,width=width,same_origin_key_document=True,one_ticket=True)
    except Exception:
     await page.screenshot(path=str(OUT/f'cutover98-{stage}-failure.png'),full_page=True);(OUT/f'cutover98-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()


async def recovery():
 await queue_recovery()
 import socket,uvicorn
 from playwright.async_api import async_playwright
 for stage,width in [('first',390),('draft',1280)]:
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old98-plain-{stage}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_plain_rust_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release98-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='8c8b72e0fb473ef2c8a1aa2a3bc1071e5efd5709';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact98 server not ready')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=await b.new_context(viewport={'width':width,'height':844},java_script_enabled=False)
    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page()
    try:
     if stage=='first':
      postpath=F.path(KINDS[0]);await page.goto(origin+postpath+'?mode=native');await page.wait_for_load_state('networkidle')
      for d in await page.locator('form[data-simpan-luring] details').all():
       if not await d.get_attribute('open'):await d.locator('summary').first.click()
      await page.locator('select[name=supplier_id]').select_option('1')
      for n,v in [('berat_kg','15000'),('nomor_polisi','W 874 CT'),('nama_sopir','Sopir baru cutover '+str(C)),('jumlah_karung','200'),('tara_per_karung_kg','0.25'),('berat_acuan_kg','9900')]:await page.locator('[name="'+n+'"]').fill(v)
      button=page.locator('form[data-simpan-luring] button[type=submit]')
     else:
      async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
       A.auth(c);p=await F.payload(c,KINDS[0]);z=await plain(c,p);id=R.V.ident(z)
      postpath=f'/timbangan/tiket/{id}';await page.goto(origin+postpath+'?mode=native');await page.wait_for_load_state('networkidle');await page.locator('[name=berat_kg]').fill('5000')
      assert await page.locator('[name=native_receipt_proof]').count()==1
      button=page.locator('button[value=sementara]')
     key=await page.locator('[name=kunci]').input_value()
     # Keep the exact old document and its issued key/proof; only switch the server.
     old_url=page.url;old.terminate();await asyncio.wait_for(old.wait(),12);old=None
     server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     assert page.url==old_url and await page.locator('[name=kunci]').input_value()==key
     async with page.expect_response(lambda z:z.request.method=='POST'and z.url==origin+postpath)as pending:await button.click()
     z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust'
     await page.wait_for_load_state('networkidle');answer=await receipt(key);id=P.ident(answer)
     s=await B.snapshot(id);assert s['audits'].count('SIMPAN_TIMBANG_1')==1 and s['audits'].count('SIMPAN_SEMENTARA')==(stage=='draft')
     await page.screenshot(path=str(OUT/f'cutover98-plain-{stage}-{width}.png'),full_page=True)
     record('exact98-plain-old-form-submits-to-new-rust',stage=stage,width=width,same_origin_key_proof=True,one_ticket=True)
    except Exception:
     await page.screenshot(path=str(OUT/f'cutover98-plain-{stage}-failure.png'),full_page=True);(OUT/f'cutover98-plain-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()




async def identity_gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for index,cap in enumerate(['first_new_vehicle_v1','first_driver_identity_v1']):
   p=await F.payload(c,KINDS[0],nomor_polisi=f'W {880+index} FB',nama_sopir=f'Sopir fallback identitas {C} {index}');caps=dict(B.rr._KEMAMPUAN);B.rr._KEMAMPUAN.pop(cap);post=B.rr._KLIEN.post;calls=[]
   async def forbid(*a,**kw):calls.append(a[0]);raise AssertionError('Missing identity capability must select Native98 before RPC')
   B.rr._KLIEN.post=forbid
   try:
    z=await send(c,p);assert not calls and z.headers.get('x-teraflow-plain-external-incoming-writer')is None and z.headers.get('x-teraflow-native-plain-receipt')=='v1'
    id=R.V.ident(z);s=await B.snapshot(id);assert s['audits'].count('SIMPAN_TIMBANG_1')==1
   finally:B.rr._KLIEN.post=post;B.rr._KEMAMPUAN=caps
   before=await A.counts();assert R.V.ident(await send(c,p))==id and await A.counts()==before
   record('external-new-identity-capability-selects-native98-before-RPC',capability=cap)

async def main():
 try:
  await F.seed()
  async with B.Session()as db:await db.execute(text("INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id)VALUES('alias sintetis','Alias sintetis',910)"));await db.commit()
  await B.rr.mulai();assert B.rr._KEMAMPUAN.get('first_regular_plain_external_v1')and B.rr._KEMAMPUAN.get('second_regular_plain_external_draft_v1')
  phase=os.getenv('SAVE_PHASE','api')
  if phase=='api':await api()
  elif phase=='gates':await gates()
  elif phase=='access':await access()
  elif phase=='identity-gates':await identity_gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:raise AssertionError(phase)
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,binary_sha256=BINARY,production=False),indent=2))
 finally:await B.rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
