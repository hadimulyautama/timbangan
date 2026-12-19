"""Synthetic-only complete independent Partai MASUK HTML operator loops."""
import os,sys,asyncio,json,re,hashlib,uuid
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
import httpx
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
import driver_identity_entry as D
import partai_batch_continue_entry as K
import partai_variants_entry as V
import native_plain_entry as N
B,A,P,ROOT,OUT,C,rr=D.B,D.A,D.P,D.ROOT,D.OUT,D.C,D.rr
from app.timbangan.partai_form.write import plain as M
FLAG=M.FLAG;NF=M.NATIVE_FLAG;KINDS=K.KINDS;results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,production=False),indent=2))
def path(k):return f'/timbangan/partai/{k}/baru'
async def body(c,k,weights=None,action='sementara',qty='3',**kw):return await V.payload(c,k,berat_kg=['12,345']if weights is None else weights,aksi=action,jumlah_karung=qty,**kw)
async def continuation(c,id,weights=None,action='sementara',qty='4',**kw):
 z=await c.get(f'/timbangan/partai/{id}?mode=native');assert z.status_code==200,(z.status_code,z.text[:100])
 key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',z.text).group(1);proof=re.search(r'name="native_receipt_proof" value="([^"]+)"',z.text)
 p=dict(kunci=key,berat_kg=['3','3']if weights is None else weights,aksi=action,jumlah_karung=qty)
 if proof:p['native_receipt_proof']=proof.group(1)
 return{**p,**kw}
async def post(c,k,p,id=None):return await c.post(path(k)if id is None else f'/timbangan/partai/{id}',data=p)
async def saved(c,k,p,id=None,native=False):
 prior=os.getenv(FLAG,'1');os.environ[FLAG]='0'if native else prior
 try:z=await post(c,k,p,id)
 finally:os.environ[FLAG]=prior

 if z.status_code!=303 or 'ok='not in z.headers.get('location',''):
  (OUT/f'failure-response-{C}.html').write_text(z.text)
 id=N.ident(z);assert(z.headers.get('x-teraflow-plain-partai-writer')=='laravel-rust')!=native,(native,k,dict(z.headers));return id,z
async def new(c,k='GABAH_BASAH',**kw):
 p=await body(c,k,**kw);id,z=await saved(c,k,p);return id,p,z
async def receipt(key):
 async with B.Session()as db:r=await db.get(B.TimbanganKiriman,key);return json.loads(r.jawaban)if r is not None and r.jawaban else None
async def state(id):
 d=await K.state(id)
 def normalize(x):
  if isinstance(x,dict):return{k:normalize(v)for k,v in x.items()if'waktu'not in k and k not in('updated_at','created_at')}
  if isinstance(x,list):return[normalize(v)for v in x]
  return x
 return normalize(d)
async def print_rows(id):
 from app.timbangan import cetak,bukti
 async with B.Session()as db:b,rule,umum=await cetak.bahan(db,id,await db.get(B.TimbanganAkun,101));return bukti.baris_angka(b.trx,umum['arah_masuk'])
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for k in KINDS:
   for mode in('append-close','append-finish','direct'):
    ids=[];firsts=[]
    for native in(True,False):
     weights=['12,345']if mode=='append-close'else['123,4567','','0,0005','0,0005']if mode=='append-finish'else['3','3','3']
     p=await body(c,k,weights,'selesai'if mode=='direct'else'sementara');id,_=await saved(c,k,p,native=native);ids.append(id);firsts.append(p)
     raw=await D.V.raw(id);original=raw['steps'][0];assert float(original['berat_kg'])>0 and original['waktu']and raw['ticket']['nomor_polisi']is None
     if mode!='direct':
      if mode=='append-close':
       await saved(c,k,await continuation(c,id),id,native=native)
       for qty in('7',''):
        p2=await continuation(c,id,weights=[''],qty=qty);before=await B.snapshot(id);await saved(c,k,p2,id,native=native);after=await B.snapshot(id)
        assert after['audits']==before['audits']and after['timbang1_kg']==before['timbang1_kg'];counts=await D.counts();assert N.ident(await post(c,k,p2,id))==id and await D.counts()==counts
       p2=await continuation(c,id,weights=[''],action='selesai',qty='7')
      else:p2=await continuation(c,id,weights=['12,345','0,0005','0,0005'],action='selesai',qty='7')
      await saved(c,k,p2,id,native=native);raw=await D.V.raw(id);assert raw['steps'][0]==original
     raw=await D.V.raw(id);assert raw['ticket']['status_tiket']=='SELESAI'and raw['ticket']['timbang2_kg']is None
     counts=await D.counts();assert N.ident(await post(c,k,p))==id and await D.counts()==counts
    left,right=await state(ids[0]),await state(ids[1]);assert left==right,(k,mode,left,right)
    assert await print_rows(ids[0])==await print_rows(ids[1]);record('full-HTML-Native-Rust-parity-weights-rounding-cargo-audits-receipt',kind=k,mode=mode)
  assert await D.outside()==protected;record('stock-order-PF-receipts-invariant',tables=len(protected))
  for k in(KINDS[0],KINDS[-1]):
   p,q=await body(c,k),await body(c,k);before=await D.counts();zs=await asyncio.gather(*(post(c,k,p)for _ in range(4)));id=N.ident(zs[0]);assert len({N.ident(z)for z in zs})==1
   after=await D.counts();assert all(after[t]==before[t]+1 for t in('timbangan_transaksi','timbangan_audit','timbangan_kiriman'));assert(await post(c,k,{**p,'jumlah_karung':'8'})).status_code==409 and await D.counts()==after
   other=N.ident(await post(c,k,q));assert other!=id
   async with B.Session()as db:codes=list(await db.scalars(text('SELECT kode FROM timbangan_transaksi WHERE id IN(:a,:b)'),{'a':id,'b':other}));assert len(set(codes))==2
   for payload,ticket in((p,id),(q,other)):
    before=await D.counts();assert N.ident(await post(c,k,payload))==ticket and await D.counts()==before
   for action,weights in[('sementara',['3','3']),('sementara',['']),('selesai',['2','2'])]:
    p2=await continuation(c,id,weights=weights,action=action);before=await D.counts();zs=await asyncio.gather(*(post(c,k,p2,id)for _ in range(4)));assert all(N.ident(z)==id for z in zs)
    after=await D.counts();assert after['timbangan_penimbangan']==before['timbangan_penimbangan']+sum(bool(x)for x in weights)and after['timbangan_kiriman']==before['timbangan_kiriman']+1
    assert after['timbangan_audit']==before['timbangan_audit']+(1 if weights[0]else 0)+(action=='selesai')
   record('four-parallel-retries-two-distinct-intents-official-numbers-no-third',kind=k)

STAGES=('create','direct','append','metadata','finish','add_finish')
async def prepare(c,k,stage):
 if stage in('create','direct'):return None,await body(c,k,['3','3'],action='selesai'if stage=='direct'else'sementara')
 id,_,_=await new(c,k)
 return id,await continuation(c,id,weights=['']if stage in('metadata','finish')else['3','3'],action='selesai'if stage in('finish','add_finish')else'sementara')
def capability(stage):return 'partai_'+('create'if stage=='direct'else'append'if stage=='metadata'else stage)+'_plain_v1'
async def old_source(k,p,id=None,queued=False):
 file=ROOT/'tools'/f'partai103-{C}.json';file.write_text(json.dumps(dict(payload=p,id=id,path=path(k)if id is None else f'/timbangan/partai/{id}',headers=A.headers(p)if queued else None)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_plain_legacy.py'),env={**os.environ,'LEGACY_PAYLOAD':str(file)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);data,_=await child.communicate();assert child.returncode==0,data.decode();return json.loads(data.decode().split('RESULT=')[-1])
 finally:file.unlink(missing_ok=True)
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if not(C==41 and os.getenv('GATE_RESUME')=='legacy'):
   for stage in STAGES:
    for gate in('flag','capability','old-binary'):
     k=KINDS[-1]if stage in('direct','metadata','add_finish')else KINDS[0];id,p=await prepare(c,k,stage);caps=dict(rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN']
     if gate=='flag':os.environ[FLAG]='0'
     elif gate=='capability':rr._KEMAMPUAN.pop(capability(stage))
     else:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release103-reader');await rr.mulai()
     old=rr._KLIEN.post
     async def forbid(*a,**kw):raise AssertionError('Fallback must precede RPC')
     rr._KLIEN.post=forbid
     try:z=await post(c,k,p,id);N.ident(z);assert z.headers.get('x-teraflow-plain-partai-writer')is None and z.headers.get('x-teraflow-native-plain-receipt')=='v1'
     finally:
      rr._KLIEN.post=old;os.environ[FLAG]='1'
      if gate=='old-binary':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
      else:rr._KEMAMPUAN=caps
     record('pre-RPC-compatible-Native-fallback',stage=stage,gate=gate)
   for flag in(FLAG,NF):
    jobs=[(stage,*await prepare(c,KINDS[0],stage))for stage in STAGES];await rr.tutup();os.environ[flag]='0';await rr.mulai();os.environ[flag]='1'
    try:
     for stage,id,p in jobs:
      before=await D.counts();z=await post(c,KINDS[0],p,id);assert z.status_code==409 and await D.counts()==before and await receipt(p['kunci'])is None,(stage,z.status_code,z.text[:100]);record('backend-independent-flags-deny-prepared-plan',stage=stage,flag=flag)
    finally:await rr.tutup();os.environ[flag]='1';await rr.mulai()
   for stage in STAGES:
    k=KINDS[-1];id,p=await prepare(c,k,stage);old=rr._KLIEN.post;baseline={}
    async def pending(*a,**kw):
     plan=json.loads(kw['json']['payload'])
     async with B.Session()as db:db.add(B.TimbanganKiriman(kunci=plan['key'],akun_id=101,jalur=plan['path'],sidik=plan['fingerprint']));await db.commit()
     baseline.update(await D.counts());return await old(*a,**kw)
    rr._KLIEN.post=pending
    try:z=await post(c,k,p,id);assert z.status_code==503 and await D.counts()==baseline and await receipt(p['kunci'])is None
    finally:rr._KLIEN.post=old
    record('pending-between-preflight-and-RPC-never-adopted',stage=stage)
  for k in(KINDS[0],KINDS[-1]):
   if not(C==41 and os.getenv('GATE_RESUME')=='legacy'and k==KINDS[0]):
    id,p,_=await new(c,k);before=await D.counts();os.environ[NF]='0'
    try:
     assert N.ident(await post(c,k,p))==id and await D.counts()==before
     z=await post(c,k,await continuation(c,id),id);assert z.status_code==503 and await D.counts()==before
    finally:os.environ[NF]='1'
    record('Native-floor-replay-only-holds-new-intents',kind=k)
    p,q=await continuation(c,id),await continuation(c,id);await saved(c,k,p,id);before=await D.counts();assert(await post(c,k,q,id)).status_code==409 and await D.counts()==before;record('stale-form-denied-before-write',kind=k)
    # Exact103 completed HTML could already have committed multiple steps: no blind adoption/retry.
    p=await body(c,k,['3','3']);old=await old_source(k,p);id=old['id'];assert old['receipt']is None;before=await D.counts()
    z=await post(c,k,p);assert z.status_code==503 and 'Coba lagi kiriman yang sama'not in z.text and await D.counts()==before
    legacy=await continuation(c,id);legacy.pop('native_receipt_proof');z=await post(c,k,legacy,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'not in z.text and await D.counts()==before
    # Reviewing the actual ticket obtains a new proved action without rewriting its existing rows.
    original=(await D.V.raw(id))['steps'];await saved(c,k,await continuation(c,id,weights=[''],action='selesai'),id);assert(await D.V.raw(id))['steps']==original
    record('exact103-unknown-HTML-ACK-hold-and-reviewed-same-ticket-finish',kind=k)
   for key in('','legacy-'+uuid.uuid4().hex[:12]):
    p=await body(c,k);p['kunci']=key;z=await post(c,k,p);N.ident(z);assert z.headers.get('x-teraflow-plain-partai-writer')is None and await receipt(key)is None
   record('legacy-noncanonical-UUID-preserved-Native',kind=k)
   # Queued transport remains JSON; canonical receipt can cross transport and exact103 queued reader.
   id,p,_=await new(c,k);before=await D.counts();z=await c.post(path(k),data=p,headers=A.headers(p));assert z.status_code==200 and P.ident(z.json())==id and await D.counts()==before
   old=await old_source(k,p,queued=True);assert old['id']==id and old['receipt']and await D.counts()==before
   q=await continuation(c,id,weights=['3','3'],action='selesai');z=await c.post(f'/timbangan/partai/{id}',data=q,headers=A.headers(q));assert z.status_code==200 and z.headers.get('x-teraflow-plain-partai-writer')is None
   before=await D.counts();assert N.ident(await post(c,k,q,id))==id and await D.counts()==before
   record('queued-JSON-HTML-replay-exact103-queued-reader',kind=k)
  from starlette.responses import Response
  from app.timbangan.main import health
  for flag in('ready',FLAG,NF):
   if flag!='ready':os.environ[flag]='0'
   try:r=Response();h=await health(r);assert h['status']=='ok'and h['skema']['selaras']and r.headers['x-teraflow-plain-partai-writer']==('laravel-rust-ready'if flag=='ready'else'native')
   finally:
    if flag!='ready':os.environ[flag]='1'
  record('health-readiness-independent-floor')
async def safety():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for stage in STAGES:
   for native in(False,True):
    k=KINDS[0]if native else KINDS[-1];id,p=await prepare(c,k,stage);original=B.service._simpan_timbang_pertama_native;append=B.service.tambah_penimbangan;finish=B.service.selesaikan_partai;rpc=rr._KLIEN.post;commit=N.N._commit
    if native:
     os.environ[FLAG]='0'
     async def lost(db):await commit(db);raise OperationalError('COMMIT',{},OSError('synthetic Native ACK lost'))
     N.N._commit=lost
    else:
     async def forbid(*a,**kw):raise AssertionError('No Native after dispatch')
     async def lost(*a,**kw):
      z=await rpc(*a,**kw);assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic Rust committed ACK lost')
     rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbid;B.service.tambah_penimbangan=forbid;B.service.selesaikan_partai=forbid
    try:z=await post(c,k,p,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'in z.text
    finally:os.environ[FLAG]='1';N.N._commit=commit;rr._KLIEN.post=rpc;B.service._simpan_timbang_pertama_native=original;B.service.tambah_penimbangan=append;B.service.selesaikan_partai=finish
    before=await D.counts();ticket=N.ident(await post(c,k,p,id));assert await D.counts()==before;await rr.tutup()
    try:assert N.ident(await post(c,k,p,id))==ticket and await D.counts()==before
    finally:await rr.mulai()
    record('commit-ACK-lost-no-second-writer-same-key-Native-floor-replay',stage=stage,native=native)
    # Failure at receipt write must roll back even multi-row first/direct/final metadata.
    id,p=await prepare(c,k,stage);before=await D.counts();numbers=await P.numbers();raw=await D.V.raw(id)if id else None
    async with B.Session()as db:
     await db.execute(text("CREATE FUNCTION fixture_receipt_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.jawaban IS NOT NULL THEN RAISE EXCEPTION 'synthetic atomic receipt rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_receipt_fail BEFORE UPDATE ON timbangan_kiriman FOR EACH ROW EXECUTE FUNCTION fixture_receipt_fail()'));await db.commit()
    os.environ[FLAG]='0'if native else'1'
    try:z=await post(c,k,p,id);assert z.status_code==503 and await D.counts()==before and await P.numbers()==numbers and await receipt(p['kunci'])is None
    finally:
     os.environ[FLAG]='1'
     async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_receipt_fail ON timbangan_kiriman'));await db.execute(text('DROP FUNCTION fixture_receipt_fail()'));await db.commit()
    if id:assert await D.V.raw(id)==raw
    await saved(c,k,p,id);record('atomic-all-rows-number-cargo-audits-receipt-rollback',stage=stage,native=native)
  assert await D.outside()==protected;record('safety-stock-order-PF-receipts-invariant',tables=len(protected))

async def edges():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for stage in STAGES:
   id,p=await prepare(c,KINDS[-1],stage);old=rr._KLIEN.post;before=await D.counts()
   async def revoked(*a,**kw):
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
    return await old(*a,**kw)
   rr._KLIEN.post=revoked
   try:z=await post(c,KINDS[-1],p,id);assert z.status_code==403 and await D.counts()==before and await receipt(p['kunci'])is None
   finally:
    rr._KLIEN.post=old
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   record('revoked-after-preflight-denied-no-write',stage=stage)
  for k in(KINDS[0],KINDS[-1]):
   # Different authenticated role may legitimately continue, but cannot reuse the first actor's key.
   id,p,_=await new(c,k);initial=(await D.V.raw(id))['steps']
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
    admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));before=await D.counts();assert(await post(admin,k,p)).status_code==403 and await D.counts()==before
    q=await continuation(admin,id,action='selesai');await saved(admin,k,q,id)
   raw=await D.V.raw(id);assert raw['steps'][:len(initial)]==initial and raw['ticket']['timbang1_petugas_id']==101 and raw['ticket']['timbang2_petugas_id']==102
   async with B.Session()as db:r=await db.get(B.TimbanganKiriman,q['kunci']);assert r.akun_id==102
   record('two-real-actors-original-rows-unchanged-key-owner-enforced',kind=k)
   # Actual concurrent intents use a snapshot version; one stale action must be reviewed.
   for final_first in(False,True):
    id,_,_=await new(c,k);a=await continuation(c,id);b=await continuation(c,id,weights=[''],action='selesai');plans=[];event=asyncio.Event();old=rr._KLIEN.post
    async def barrier(*args,**kw):
     plans.append(json.loads(kw['json']['payload'])['key'])
     if len(plans)==2:event.set()
     await asyncio.wait_for(event.wait(),5);return await old(*args,**kw)
    rr._KLIEN.post=barrier
    try:zs=await asyncio.gather(post(c,k,b,id),post(c,k,a,id))if final_first else await asyncio.gather(post(c,k,a,id),post(c,k,b,id))
    finally:rr._KLIEN.post=old
    assert sorted(z.status_code for z in zs)==[303,409];raw=await D.V.raw(id)
    if raw['ticket']['status_tiket']=='TERBUKA':await saved(c,k,await continuation(c,id,weights=[''],action='selesai'),id)
    raw=await D.V.raw(id);assert raw['ticket']['status_tiket']=='SELESAI'and len(raw['steps'])in(1,3)and sum(x['aksi']=='SELESAI_PARTAI'for x in raw['audits'])==1
    record('prepared-add-versus-close-race-version-conflict-and-reviewed-close',kind=k,final_scheduled_first=final_first,rows=len(raw['steps']))
   for stage in('create','append','add_finish'):
    for change in({'berat_kg':['3','501']},{'jumlah_karung':'-1'}):
     id,p=await prepare(c,k,stage);p.update(change);before=await D.counts();raw=await D.V.raw(id)if id else None;os.environ[FLAG]='0'
     try:n=await post(c,k,p,id)
     finally:os.environ[FLAG]='1'
     z=await post(c,k,p,id);assert z.status_code==n.status_code==303 and 'err='in z.headers['location']and await D.counts()==before and await receipt(p['kunci'])is None
     if id:assert await D.V.raw(id)==raw
     record('invalid-HTML-Native-parity-atomic-no-partial-rows',kind=k,stage=stage,field=next(iter(change)))
   id,p,_=await new(c,k);q=await continuation(c,id);original=(await D.V.raw(id))['steps'];z=await c.post(f'/timbangan/transaksi/{id}/batal',data={'alasan':'Pembatalan fixture sintetis'});assert z.status_code==303 and 'ok='in z.headers['location']
   before=await D.counts();assert N.ident(await post(c,k,p))==id and await D.counts()==before and(await D.V.raw(id))['steps']==original
   assert(await post(c,k,q,id)).status_code==409 and await D.counts()==before and(await D.V.raw(id))['ticket']['status_transaksi']=='VOID';record('cancellation-keeps-readings-replay-no-resurrection-stale-append-denied',kind=k)
   # A foreign-company session cannot reach a writer; DB fence is also tested in the signed service envelope.
   p=await body(c,k);before=await D.counts();token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={B.security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as foreign:
    foreign.cookies.set(B.security.NAMA_COOKIE,token);z=await post(foreign,k,p);assert z.status_code==303 and 'ok='not in z.headers.get('location','')and await D.counts()==before
   record('foreign-company-session-denied',kind=k)
  # Each continued unit rechecks optional integration pointers under the ticket lock.
  for stage in('append','metadata','finish','add_finish'):
   k=KINDS[0];id,p=await prepare(c,k,stage);before=await D.counts();raw=await D.V.raw(id)
   async with B.Session()as owner:
    await owner.execute(text('SELECT id FROM timbangan_transaksi WHERE id=:id FOR UPDATE'),{'id':id});job=asyncio.create_task(post(c,k,p,id))
    try:
     for _ in range(150):
      async with B.Session()as db:waiting=await db.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE wait_event_type='Lock'AND query LIKE '%to_jsonb(t)%FOR UPDATE%')"))
      if waiting:break
      await asyncio.sleep(.01)
     else:raise AssertionError('Rust did not wait for canonical ticket lock')
     await owner.execute(text("INSERT INTO retur_rincian(timbangan_transaksi_id,muatan,input_by,wajib_manual)VALUES(:id,'[]'::json,1,false)"),{'id':id});await owner.commit();z=await job;assert z.status_code==409 and await D.counts()==before and await D.V.raw(id)==raw
     class ExistingSelected(Exception):pass
     old=rr._KLIEN.post;native=B.service.tambah_penimbangan if stage in('append','add_finish')else B.service.selesaikan_partai
     async def no_rpc(*a,**kw):raise AssertionError('Linked Partai must stay out of new HTML writer')
     async def existing(*a,**kw):raise ExistingSelected()
     rr._KLIEN.post=no_rpc
     # Metadata-only has no weighing callback: patch the route-level read after plain guards decline.
     if stage=='metadata':target=B.service.ambil_transaksi
     else:target=native
     name='ambil_transaksi'if stage=='metadata'else'tambah_penimbangan'if stage in('append','add_finish')else'selesaikan_partai';setattr(B.service,name,existing)
     try:
      try:await post(c,k,p,id);raise AssertionError('Expected existing path')
      except ExistingSelected:pass
      assert await D.counts()==before and await receipt(p['kunci'])is None
     finally:rr._KLIEN.post=old;setattr(B.service,name,target)
    finally:
     if not job.done():job.cancel()
     async with B.Session()as db:await db.execute(text('DELETE FROM retur_rincian WHERE timbangan_transaksi_id=:id'),{'id':id});await db.commit()
   record('concurrent-link-rejected-under-lock-existing-path-only',stage=stage)

async def browser():
 from playwright.async_api import async_playwright,expect
 os.environ['TERAFLOW_REACT_PARTAI_FORM']='0'
 async def html(page):
  await page.wait_for_load_state('networkidle');links=page.locator('noscript a')
  if await links.count():await links.first.click();await page.wait_for_load_state('networkidle')
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width in(390,1280):
     for k in(KINDS[0],KINDS[-1]):
      ctx=await b.new_context(viewport={'width':width,'height':844},java_script_enabled=False,reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();label=f'{k}-{width}-nojs';old=rr._KLIEN.post
      async def submit(action,lose=False):
       form=page.locator('form[data-simpan-luring]');route=await form.get_attribute('action');key=await form.locator('[name=kunci]').input_value()
       async def lost(*a,**kw):
        z=await old(*a,**kw)
        if a[0].startswith('/api/v1/partai/')and a[0]in('/api/v1/partai/buat-sementara','/api/v1/partai/tambah-sementara','/api/v1/partai/selesai','/api/v1/partai/tambah-selesai'):assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic no-JS committed ACK lost')
        return z
       if lose:rr._KLIEN.post=lost
       async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+route)as pending:await form.locator('button[value='+action+']').click()
       z=await pending.value;assert not z.request.headers.get('x-timbangan-kiriman')
       if lose:
        assert z.status==503;await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==key;before=await D.counts();rr._KLIEN.post=old
        await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();await page.wait_for_load_state('networkidle');assert await D.counts()==before
       else:assert z.status==303 and z.headers.get('x-teraflow-plain-partai-writer')=='laravel-rust'
       await html(page);answer=await receipt(key);assert answer;return P.ident(answer)
      try:
       await page.goto(origin+'/timbangan/pilih/MASUK?partai=1&mode=native');await page.locator('a[href="'+path(k)+'"]').click();await html(page);await page.locator('[name=supplier_id]').select_option('1');await page.locator('[name=berat_kg]').fill('12,345');await page.locator('[name=jumlah_karung]').fill('3')
       await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True);id=await submit('sementara',lose=width==390 and k==KINDS[0]);await page.goto(origin+'/timbangan/tiket?tab=partai&mode=native');await page.locator(f'a[href="/timbangan/partai/{id}"],a[href^="/timbangan/partai/{id}?"]').first.click();await html(page)
       assert await page.locator('[name=native_receipt_proof]').count()==1;await page.locator('[name=berat_kg]').fill('3');await page.locator('[name=jumlah_karung]').fill('4');assert await submit('sementara',lose=width==1280 and k==KINDS[-1])==id
       await page.locator('[name=berat_kg]').fill('');await page.locator('[name=jumlah_karung]').fill('5');before=await B.snapshot(id);assert await submit('sementara')==id;assert(await B.snapshot(id))['audits']==before['audits']
       await page.screenshot(path=str(OUT/(label+'-continued.png')),full_page=True);await page.locator('[name=berat_kg]').fill('');assert await submit('selesai')==id;raw=await D.V.raw(id);assert raw['ticket']['status_tiket']=='SELESAI'and len(raw['steps'])==2 and len(raw['audits'])==3 and float(raw['ticket']['timbang1_kg'])==15.345
       await page.screenshot(path=str(OUT/(label+'-detail.png')),full_page=True)
       before=await D.counts();await page.locator(f'a[href="/timbangan/transaksi/{id}/cetak"]').first.click();await page.wait_for_load_state('networkidle');assert await D.counts()==before
       await page.screenshot(path=str(OUT/(label+'-print-options.png')),full_page=True);await page.goto(origin+'/timbangan/transaksi?tab=partai&mode=native');await expect(page.locator(f'a[href^="/timbangan/transaksi/{id}"]').first).to_be_visible();await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True);record('operator-nojs-first-active-add-metadata-finish-detail-history',kind=k,width=width,rows=2,audits=3)
       await page.goto(origin+path(k)+'?mode=native');await page.locator('[name=supplier_id]').select_option('1');await page.locator('[name=berat_kg]').fill('7,5');await page.locator('[name=jumlah_karung]').fill('2');direct=await submit('selesai');assert(await B.snapshot(direct))['status_tiket']=='SELESAI';await page.screenshot(path=str(OUT/(label+'-direct-finish.png')),full_page=True);record('operator-nojs-direct-finish',kind=k,width=width)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:rr._KLIEN.post=old;await ctx.close()
   finally:await b.close()

async def recovery():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 for stage,k,ui,width in[('create',KINDS[-1],'native',390),('add_finish',KINDS[0],'react',1280)]:
  os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'if ui=='react'else'0';sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'old103-{stage}.log').open('w');id=None
  if stage=='add_finish':
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:A.auth(c);id,_,_=await new(c,k,weights=['3','3','3'])
  route=path(k)if id is None else f'/timbangan/partai/{id}'
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_plain_legacy.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'LEGACY_SOURCE':'103'},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='7860ea735e6601f916f779c88ef9ac9287bce729';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact103 fixture not ready')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await __import__('transfer_entry').context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     key=await K.E.browser_prepare(page,origin,k,ui,True)if id is None else await K.prepare_existing(page,origin,id,ui,weights=('3','3'))
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await D.counts();await ctx.set_offline(True);await page.locator('button[value='+('sementara'if stage=='create'else'selesai')+']').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await D.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+route)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-plain-partai-writer')is None;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc;answer=await receipt(key);ticket=P.ident(answer)
     if id is not None:assert ticket==id
     id=ticket;before=await D.counts();request=z.request;headers={k:v for k,v in(await request.all_headers()).items()if k in('content-type','x-timbangan-kiriman','x-timbangan-akun','x-timbangan-waktu','x-timbangan-luring')}
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:A.auth(c);retry=await c.post(route,content=request.post_data,headers=headers);assert retry.status_code==200 and retry.json()==answer and await D.counts()==before
     await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     if stage=='create':
      await K.prepare_existing(page,origin,id,ui,weights=('3','3'));key2=await page.locator('[name=kunci]').input_value()
      async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/partai/{id}')as second:await page.locator('button[value=selesai]').click()
      z2=await second.value;assert z2.status==200 and P.ident(await receipt(key2))==id
     await K.E.check_result(page,origin,id);raw=await D.V.raw(id);assert raw['ticket']['status_tiket']=='SELESAI'and len(raw['steps'])==5 and len(raw['audits'])==4 and not errors,errors
     await page.screenshot(path=str(OUT/f'old103-{stage}-{ui}-{width}-history.png'),full_page=True);record('exact103-offline-old-tab-same-document-queue-cutover-to-final-history',stage=stage,kind=k,ui=ui,width=width,rows=5,audits=4)
    except Exception:
     await page.screenshot(path=str(OUT/f'old103-{stage}-failure.png'),full_page=True);(OUT/f'old103-{stage}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await asyncio.wait_for(task,12)
   sock.close();log.close()

async def readiness():
 from starlette.responses import Response
 from app.timbangan.main import health
 flags=['TERAFLOW_RUST_PARTAI_BUAT_VARIAN','TERAFLOW_RUST_PARTAI_BUAT_MULTI','TERAFLOW_RUST_PARTAI_BUAT_SELESAI','TERAFLOW_RUST_PARTAI_BUAT_EKSTERNAL','TERAFLOW_RUST_PARTAI_BATCH_LANJUT']
 for flag in flags:
  old=os.getenv(flag);os.environ[flag]='0'
  try:r=Response();h=await health(r);assert h['status']=='ok'and h['skema']['selaras']and r.headers['x-teraflow-plain-partai-writer']=='native'and r.headers['x-teraflow-native-plain-partai-receipt']=='native-ready'
  finally:
   if old is None:os.environ.pop(flag,None)
   else:os.environ[flag]=old
  record('health-dependent-variant-capability-not-overstated',flag=flag)
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  # Supplier validation still belongs to Native canonical logic and the shared master namespace.
  from hmu_core import Supplier
  from app.models import Pelanggan
  async with B.Session()as db:db.add(Supplier(id=2,nama_supplier='Pemasok kedua sintetis',kledo_contact_id=992));db.add(Pelanggan(id=3,nama_pelanggan='Hanya pelanggan sintetis',kledo_contact_id=603));await db.commit()
  for k in(KINDS[0],KINDS[-1]):
   p=await body(c,k,supplier_id='3');before=await D.counts();z=await post(c,k,p);assert z.status_code==303 and 'err='in z.headers['location']and await D.counts()==before
   p['supplier_id']='2';id,_=await saved(c,k,p);raw=await D.V.raw(id);assert raw['ticket']['supplier_id']==2 and raw['ticket']['pelanggan_id']is None
   await saved(c,k,await continuation(c,id,weights=[''],action='selesai'),id);record('supplier-namespace-invalid-rejected-second-valid-supplier-full-loop',kind=k)
  # Authenticated service envelope for the wrong company is rejected again in PostgreSQL.
  import base64,hmac
  for stage in('create','append','metadata','finish','add_finish'):
   id,p=await prepare(c,KINDS[0],stage);before=await D.counts();old=rr._KLIEN.post
   async def foreign(*a,**kw):
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C
    wire=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={**kw['headers'],'x-riwayat-proof':wire,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,wire.encode(),hashlib.sha256).digest()).decode().rstrip('=')};return await old(*a,**kw)
   rr._KLIEN.post=foreign
   try:z=await post(c,KINDS[0],p,id);assert z.status_code==403 and await D.counts()==before and await receipt(p['kunci'])is None
   finally:rr._KLIEN.post=old
   record('backend-wrong-company-service-envelope-denied',stage=stage)

async def main():
 from app.timbangan import klien_produksi
 old=klien_produksi._minta;writes=[]
 async def boundary(method,*a,**kw):
  if method!='GET':writes.append(method);raise AssertionError('No PF business writes in independent Partai')
  return await old(method,*a,**kw)
 klien_produksi._minta=boundary
 try:
  await D.seed()
  async with B.Session()as db:
   await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai)VALUES('identitas_perusahaan',:v) ON CONFLICT(kunci)DO UPDATE SET nilai=excluded.nilai"),{'v':json.dumps(dict(nama='Perusahaan sintetis '+str(C),alamat='Alamat fixture',telepon='',email='',website='',logo=''))});await db.commit()
  await rr.mulai();assert rr._KEMAMPUAN.get('partai_create_plain_v1')
  await globals()[os.getenv('SAVE_PHASE','api')]();assert not writes
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest(),production=False),indent=2))
 finally:klien_produksi._minta=old;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
