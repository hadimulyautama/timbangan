"""Synthetic-only manual return pair HTML, preserving direction and zero packaging tare."""
import os,sys,asyncio,json,hashlib
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
import httpx
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
import driver_identity_entry as D
import return_incoming_entry as IN
import return_outgoing_entry as OUTGO
import native_plain_entry as V
B,A,P,ROOT,OUT,C,rr=D.B,D.A,D.P,D.ROOT,D.OUT,D.C,D.rr
from app.timbangan.barang_masuk.write import native_plain as N
from app.timbangan.retur_masuk.write import plain as M
FLAG=M.FLAG;NF=M.NATIVE_FLAG;FAMILIES=M.FAMILIES;results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,production=False),indent=2))
def source(f):return IN if f=='return_incoming'else OUTGO
def path(f,k=None):return source(f).PATH
async def payload(c,f,k=None,driver='stored',vehicle='stored',party=1,**kw):
 p=await source(f).payload(c,driver=driver,vehicle=vehicle,supplier_id=str(party));p.update(kw);return p
async def second(c,id,action='sementara',**kw):
 async with B.Session()as db:t=await db.get(B.TimbanganTransaksi,id);incoming=t.arah=='RETUR_MASUK'
 weight=('5100'if action=='sementara'else'5000')if incoming else('14900'if action=='sementara'else'15000')
 p=await V.second_payload(c,id,aksi=action,waktu=V.F.STAMP,berat_kg=weight)
 p.update(tara_per_karung_kg='12.5',berat_acuan_kg='10000',nomor_acuan='RETUR-SINTETIS');p.update(kw);return p
async def post(c,f,p,id=None,k=None):return await c.post(path(f)if id is None else f'/timbangan/tiket/{id}',data=p)
async def receipt(key):
 async with B.Session()as db:r=await db.get(B.TimbanganKiriman,key);return json.loads(r.jawaban)if r is not None and r.jawaban else None
async def saved(c,f,p,id=None,k=None,native=False):
 prior=os.getenv(FLAG,'1');os.environ[FLAG]='0'if native else prior
 try:z=await post(c,f,p,id)
 finally:os.environ[FLAG]=prior
 i=V.ident(z);assert(z.headers.get('x-teraflow-plain-return-writer')=='laravel-rust')!=native,(native,f,dict(z.headers));return i,z
async def new(c,f,k=None,**kw):
 p=await payload(c,f,**kw);id,z=await saved(c,f,p);return id,p,z
async def state(id):
 r=await D.V.raw(id);t=r['ticket'];d=await A.state(id);d.pop('timbang2_waktu_sistem',None);md=d['process']['metadata_domain']
 assert t['jasa']is False and t['jasa_id']is None and t['pengiriman_pk_id']is None
 assert (t['pelanggan_id']is not None and t['supplier_id']is None)if t['arah']=='RETUR_MASUK'else(t['supplier_id']is not None and t['pelanggan_id']is None)
 assert float(t['tara_lain_kg'])==0 and all(float(m['tara_per_karung_kg'])==0 for m in r['cargo'])
 assert d['process']['jenis_pemilik']=='pabrik'and d['process']['id_pemilik']is None
 for obj in(d,md):
  for k in('nama_sopir','nomor_polisi','kendaraan_id'):
   if k in obj:obj[k]='canonical-'+k if obj[k]is not None else None
 d['audits']=[dict(aksi=a['aksi'],ringkasan=a['ringkasan'].replace(t['nomor_polisi'],'canonical-plate'),sesudah=json.loads(a['nilai_sesudah'])if a['nilai_sesudah']else None)for a in r['audits']]
 return d
async def print_rows(id):
 from app.timbangan import cetak,bukti
 async with B.Session()as db:
  actor=await db.get(B.TimbanganAkun,101);b,rule,umum=await cetak.bahan(db,id,actor)
  return bukti.baris_angka(b.trx,umum['arah_masuk'])
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  if not(C==41 and os.getenv('API_RESUME')=='after-parity'):
   for f in FAMILIES:
    for party in(1,2):
     for driver in('stored','new','alias'):
      ps=[await payload(c,f,driver=driver,vehicle='new'if driver!='stored'else'stored',party=party)for _ in range(2)];ids=[]
      for n,p in enumerate(ps):
       id,z=await saved(c,f,p,native=n==0);ids.append(id);first=(await D.V.raw(id))['ticket'];assert first['status_tiket']=='TERBUKA'
       for action in('sementara','selesai'):await saved(c,f,await second(c,id,action),id,native=n==0)
       final=(await D.V.raw(id))['ticket'];assert all(final[a]==first[a]for a in('timbang1_kg','timbang1_waktu','tara_lain_kg','aturan_snapshot','nama_sopir','nomor_polisi','pelanggan_id','supplier_id'))
       assert float(final['berat_bermuatan_kg'])==15000 and float(final['berat_kosong_kg'])==5000 and float(final['netto_timbangan_kg'])==float(final['berat_barang_kg'])==10000
      assert await state(ids[0])==await state(ids[1]),(f,party,driver,await state(ids[0]),await state(ids[1]))
      for id,p in zip(ids,ps):
       s=await B.snapshot(id);assert all(s['audits'].count(a)==1 for a in('SIMPAN_TIMBANG_1','SIMPAN_SEMENTARA','SIMPAN_TIMBANG_2'))
       before=await D.counts();assert V.ident(await post(c,f,p))==id and await D.counts()==before
      assert await print_rows(ids[0])==await print_rows(ids[1])
      record('return-full-loop-and-receipt-Native-Rust-parity',family=f,party=party,driver=driver,first_loaded=f=='return_incoming',zero_packaging_tare=True)
  assert await D.outside()==protected
  if not(C==41 and os.getenv('API_RESUME')=='after-parity'):record('PF-stock-order-receipts-invariant',tables=len(protected))
  for f in FAMILIES:
   id,p,_=await new(c,f);before=await D.counts()
   async with B.Session()as db:printed=await db.scalar(text('SELECT count(*)FROM timbangan_cetak'))
   for stage in('open','finished'):
    if stage=='finished':await saved(c,f,await second(c,id,'selesai'),id);before=await D.counts()
    z=await c.get(f'/timbangan/transaksi/{id}/cetak');assert z.status_code==(303 if stage=='open'else 200)and await D.counts()==before,(stage,z.status_code,z.text[:100])
    async with B.Session()as db:assert await db.scalar(text('SELECT count(*)FROM timbangan_cetak'))==printed
   record('print-options-read-only-existing-receipt-contract',family=f)
   p,q=await payload(c,f),await payload(c,f);before=await D.counts();zs=await asyncio.gather(*(post(c,f,p)for _ in range(4)));id=V.ident(zs[0]);assert len({V.ident(z)for z in zs})==1
   after=await D.counts();assert all(after[t]==before[t]+1 for t in('timbangan_transaksi','timbangan_audit','timbangan_kiriman'))
   changed={**p,'berat_kg':'14000'if f=='return_incoming'else'4000'};assert(await post(c,f,changed)).status_code==409 and await D.counts()==after
   other=V.ident(await post(c,f,q));assert other!=id;before=await D.counts()
   for body,i in((p,id),(q,other)):assert V.ident(await post(c,f,body))==i
   assert await D.counts()==before
   body=await second(c,id);zs=await asyncio.gather(*(post(c,f,body,id)for _ in range(4)));assert all(V.ident(z)==id for z in zs)and(await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==1
   for _ in range(2):await saved(c,f,await second(c,id),id)
   assert(await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==3
   record('four-retries-two-intents-and-distinct-draft-actions',family=f)
   # Wrong physical order is rejected; same uncommitted key may be corrected.
   id,_,_=await new(c,f);p=await second(c,id,'selesai',berat_kg='16000'if f=='return_incoming'else'4000');before=await D.counts()
   n=None;os.environ[FLAG]='0'
   try:n=await post(c,f,p,id)
   finally:os.environ[FLAG]='1'
   z=await post(c,f,p,id);assert z.status_code==n.status_code==303 and 'err='in z.headers['location']and await D.counts()==before and await receipt(p['kunci'])is None
   p['berat_kg']='5000'if f=='return_incoming'else'15000';await saved(c,f,p,id);record('wrong-weigh-order-reject-and-correct-same-intent',family=f)
   # Receipt outcome includes the canonical investigation side effect exactly once.
   ids=[]
   for native in(True,False):
    id,_,_=await new(c,f);await saved(c,f,await second(c,id,'selesai',berat_acuan_kg='11000'),id,native=native);ids.append(id)
   assert await state(ids[0])==await state(ids[1]);assert(await B.snapshot(ids[1]))['checks']==1
   async with B.Session()as db:assert await db.scalar(text("SELECT count(*)FROM timbangan_audit WHERE aksi='PEMERIKSAAN_DIBUKA'AND entitas='pemeriksaan'AND entitas_id IN(SELECT id::text FROM timbangan_pemeriksaan WHERE transaksi_id=:id)"),{'id':ids[1]})==1
   record('canonical-return-inspection-one-linked-audit',family=f)
  for f in FAMILIES:
   for stage in('first','draft','final'):
    id=None if stage=='first'else(await new(c,f))[0];p=await payload(c,f)if id is None else await second(c,id,'sementara'if stage=='draft'else'selesai')
    old=rr._KLIEN.post;one=B.service._simpan_timbang_pertama_native;two=B.service._simpan_timbang_kedua_native
    async def forbid(*a,**kw):raise AssertionError('No Native after dispatch')
    async def lost(*a,**kw):
     z=await old(*a,**kw);assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK lost')
    rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbid;B.service._simpan_timbang_kedua_native=forbid
    try:z=await post(c,f,p,id);assert z.status_code==503 and p['kunci']in z.text and 'Coba lagi kiriman yang sama'in z.text
    finally:rr._KLIEN.post=old;B.service._simpan_timbang_pertama_native=one;B.service._simpan_timbang_kedua_native=two
    before=await D.counts();ticket=V.ident(await post(c,f,p,id));assert await D.counts()==before;await rr.tutup()
    try:assert V.ident(await post(c,f,p,id))==ticket and await D.counts()==before
    finally:await rr.mulai()
    record('committed-ACK-lost-no-Native-double-write-and-Native-floor-replay',family=f,stage=stage)
  await rr.tutup()
  try:
   for f in FAMILIES:
    p=await payload(c,f);id,_=await saved(c,f,p,native=True)
    for action in('sementara','selesai'):await saved(c,f,await second(c,id,action),id,native=True)
    assert(await B.snapshot(id))['status_tiket']=='SELESAI';record('whole-native-floor-sidecar-down',family=f)
  finally:await rr.mulai()
async def body_for(c,f,stage):
 if stage=='first':return None,await payload(c,f)
 id,_,_=await new(c,f);return id,await second(c,id,'sementara'if stage=='draft'else'selesai')
async def old_plain(f,p,id=None,k='GABAH_KERING'):
 file=ROOT/'tools'/f'return102-{C}.json';file.write_text(json.dumps(dict(payload=p,id=id,path=(path(f,k)if f in FAMILIES else __import__('mandiri_plain_entry').path(f,k))if id is None else f'/timbangan/tiket/{id}')))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/return_plain_legacy.py'),env={**os.environ,'LEGACY_PAYLOAD':str(file)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
  data,_=await child.communicate();assert child.returncode==0,data.decode();return json.loads(data.decode().split('RESULT=')[-1])
 finally:file.unlink(missing_ok=True)
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for f in('return_incoming','return_outgoing'):
   for stage in('first','draft','final'):
    for gate in('flag','capability','old-binary'):
     id,p=await body_for(c,f,stage);caps=dict(rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN']
     if gate=='flag':os.environ[FLAG]='0'
     elif gate=='capability':rr._KEMAMPUAN.pop(('first_'if stage=='first'else'second_')+f+'_plain_v1')
     else:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release102-reader');await rr.mulai()
     old=rr._KLIEN.post
     async def forbid(*a,**kw):raise AssertionError('Native selection must precede RPC')
     rr._KLIEN.post=forbid
     try:z=await post(c,f,p,id);V.ident(z);assert z.headers.get('x-teraflow-plain-return-writer')is None and z.headers.get('x-teraflow-native-plain-receipt')=='v1'
     finally:
      rr._KLIEN.post=old;os.environ[FLAG]='1'
      if gate=='old-binary':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
      else:rr._KEMAMPUAN=caps
     record('pre-RPC-native-compatible-selection',family=f,stage=stage,gate=gate)
  for flag in(FLAG,NF):
   jobs=[(f,stage,*await body_for(c,f,stage))for f in('return_incoming','return_outgoing')for stage in('first','draft','final')]
   await rr.tutup();os.environ[flag]='0';await rr.mulai();os.environ[flag]='1'
   try:
    for f,stage,id,p in jobs:
     before=await D.counts();z=await post(c,f,p,id);assert z.status_code==409 and await D.counts()==before and await receipt(p['kunci'])is None
     record('backend-independent-flag-rejects-prepared',family=f,stage=stage,flag=flag)
   finally:await rr.tutup();os.environ[flag]='1';await rr.mulai()
  for f in('return_incoming','return_outgoing'):
   for stage in('first','draft','final'):
    id,p=await body_for(c,f,stage);old=rr._KLIEN.post;baseline={}
    async def pending(*a,**kw):
     plan=json.loads(kw['json']['payload'])
     async with B.Session()as db:db.add(B.TimbanganKiriman(kunci=plan['key'],akun_id=101,jalur=plan['path'],sidik=plan['fingerprint']));await db.commit()
     baseline.update(await D.counts());return await old(*a,**kw)
    rr._KLIEN.post=pending
    try:z=await post(c,f,p,id);assert z.status_code==503 and await D.counts()==baseline and await receipt(p['kunci'])is None
    finally:rr._KLIEN.post=old
    record('pending-after-preflight-not-adopted',family=f,stage=stage)
   p=await payload(c,f);old=await old_plain(f,p);id=old['id'];assert old['receipt']is None
   before=await D.counts();assert V.ident(await post(c,f,p))==id and(await D.counts())['timbangan_audit']==before['timbangan_audit']
   body=await second(c,id);body.pop('native_receipt_proof');old=await old_plain(f,body,id);assert old['receipt']is None
   before=await D.counts();z=await post(c,f,body,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'not in z.text and await D.counts()==before
   await saved(c,f,await second(c,id,'selesai'),id);record('exact102-first-adoption-and-unknown-draft-ACK-hold',family=f)
   id,_,_=await new(c,f);p=await second(c,id);p.pop('native_receipt_proof');await saved(c,f,p,id)
   before=await D.counts();assert V.ident(await post(c,f,p,id))==id and await D.counts()==before;record('old-uncommitted-draft-tab-same-key',family=f)
   id,p,_=await new(c,f);before=await D.counts();os.environ[NF]='0'
   try:
    assert V.ident(await post(c,f,p))==id and await D.counts()==before
    fresh=await second(c,id);z=await post(c,f,fresh,id);assert z.status_code==503 and await D.counts()==before
   finally:os.environ[NF]='1'
   record('Native-replay-only-gate',family=f)
   # A stale proof must not turn identical weight into a different authorization.
   p,q=await second(c,id),await second(c,id);await saved(c,f,p,id);before=await D.counts()
   assert(await post(c,f,q,id)).status_code==409 and await D.counts()==before;record('stale-form-proof-denied',family=f)
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
    admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1))
    first=await payload(c,f);ticket=V.ident(await post(c,f,first));before=await D.counts();assert(await post(admin,f,first)).status_code==403 and await D.counts()==before
    body=await second(admin,ticket,'selesai');await saved(admin,f,body,ticket)
   async with B.Session()as db:t=await db.get(B.TimbanganTransaksi,ticket);r=await db.get(B.TimbanganKiriman,body['kunci']);assert t.timbang1_petugas_id==101 and t.timbang2_petugas_id==102 and r.akun_id==102
   record('two-real-actors-key-owner-and-second-actor',family=f)
   for key in('','legacy-'+os.urandom(8).hex()):
    p=await payload(c,f);p['kunci']=key;z=await post(c,f,p);V.ident(z);assert z.headers.get('x-teraflow-plain-return-writer')is None and await receipt(key)is None
   record('legacy-without-UUID-kept',family=f)
   p=await payload(c,f,driver='alias',vehicle='new');z=await c.post(path(f),data=p,headers=A.headers(p));assert z.status_code==200 and z.headers.get('x-teraflow-plain-return-writer')is None
   ticket=P.ident(z.json());before=await D.counts();assert V.ident(await post(c,f,p))==ticket and await D.counts()==before
   body=await second(c,ticket);z=await B.post(c,ticket,body);assert z.status_code==200
   before=await D.counts();assert V.ident(await post(c,f,body,ticket))==ticket and await D.counts()==before;record('existing-queue-JSON-and-HTML-replay-same-capture',family=f)
  from starlette.responses import Response
  from app.timbangan.main import health
  for gate in('ready',FLAG,NF):
   if gate!='ready':os.environ[gate]='0'
   try:r=Response();h=await health(r);assert h['status']=='ok'and h['skema']['selaras'];assert r.headers['x-teraflow-plain-return-writer']==('laravel-rust-ready'if gate=='ready'else'native')
   finally:
    if gate!='ready':os.environ[gate]='1'
  record('health-pair-flags-readiness')



async def edges():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if not(C==41 and os.getenv('EDGE_RESUME')=='party'):
   for f in('return_incoming','return_outgoing'):
    name,plate=D.newname(),D.N.plate();p,q=await payload(c,f,nama_sopir=name,nomor_polisi=plate),await payload(c,f,nama_sopir=name,nomor_polisi=plate)
    before=await D.counts();plans=[];ready=asyncio.Event();old=rr._KLIEN.post
    async def barrier(*a,**kw):
     plan=json.loads(kw['json']['payload']);assert plan['plain_return']==f and plan['queued']is False and plan.get('new_vehicle')and plan.get('driver_resolution',{}).get('mode')=='new'
     plans.append(plan['key'])
     if len(plans)==2:ready.set()
     await asyncio.wait_for(ready.wait(),5);return await old(*a,**kw)
    rr._KLIEN.post=barrier
    try:zs=await asyncio.gather(post(c,f,p),post(c,f,q))
    finally:rr._KLIEN.post=old
    ids=[V.ident(z)for z in zs];after=await D.counts();assert len(set(ids))==len(set(plans))==2 and after['drivers']==before['drivers']+1 and after['vehicles']==before['vehicles']+1 and all(after[t]==before[t]+2 for t in('timbangan_transaksi','timbangan_audit','timbangan_kiriman'))
    for body,id in zip((p,q),ids):assert V.ident(await post(c,f,body))==id
    assert await D.counts()==after;record('two-prepared-descriptors-one-master-two-tickets-no-third',family=f)
    for stage in('first','draft','final'):
     id,p=await body_for(c,f,stage);old=N._commit;os.environ[FLAG]='0'
     async def lost(db):await old(db);raise OperationalError('COMMIT',{},OSError('synthetic Native ACK lost'))
     N._commit=lost
     try:z=await post(c,f,p,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'in z.text
     finally:N._commit=old;os.environ[FLAG]='1'
     answer=await receipt(p['kunci']);before=await D.counts();assert answer and V.ident(await post(c,f,p,id))==P.ident(answer)and await D.counts()==before
     record('Native-committed-ACK-lost-Rust-replay',family=f,stage=stage)
     # All writes, including identity and number allocation, roll back on audit failure.
     id,p=await body_for(c,f,stage)
     if id is None:p.update(nama_sopir=D.newname(),nomor_polisi=D.N.plate())
     before=await D.counts();nums=await P.numbers();snap=await B.snapshot(id)if id else None
     async with B.Session()as db:
      await db.execute(text("CREATE FUNCTION fixture_pair_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END $$"));await db.execute(text('CREATE TRIGGER fixture_pair_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_pair_fail()'));await db.commit()
     try:
      z=await post(c,f,p,id);assert z.status_code==503 and await D.counts()==before and await P.numbers()==nums and await receipt(p['kunci'])is None
      if id:assert await B.snapshot(id)==snap
     finally:
      async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_pair_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_pair_fail()'));await db.commit()
     await saved(c,f,p,id);record('atomic-identity-number-cargo-audit-receipt-rollback',family=f,stage=stage)
    p=await payload(c,f,driver='alias',vehicle='new');old=rr._KLIEN.post;before=await D.counts()
    async def stale_alias(*a,**kw):
     async with B.Session()as db:await db.execute(text("UPDATE timbangan_sopir_alias SET sopir_id=913 WHERE kunci_nama='alias sintetis'"));await db.commit()
     return await old(*a,**kw)
    rr._KLIEN.post=stale_alias
    try:z=await post(c,f,p);assert z.status_code==409 and await D.counts()==before and await receipt(p['kunci'])is None
    finally:
     rr._KLIEN.post=old
     async with B.Session()as db:await db.execute(text("UPDATE timbangan_sopir_alias SET sopir_id=911 WHERE kunci_nama='alias sintetis'"));await db.commit()
    record('stale-confirmed-alias-denied',family=f)
    for stage in('first','draft','final'):
     id,p=await body_for(c,f,stage);old=rr._KLIEN.post;before=await D.counts()
     async def revoked(*a,**kw):
      async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
      return await old(*a,**kw)
     rr._KLIEN.post=revoked
     try:z=await post(c,f,p,id);assert z.status_code==403 and await D.counts()==before and await receipt(p['kunci'])is None
     finally:
      rr._KLIEN.post=old
      async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
     record('revoked-after-preflight-no-write',family=f,stage=stage)
    p=await payload(c,f);before=await D.counts();token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={B.security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as foreign:
     foreign.cookies.set(B.security.NAMA_COOKIE,token);z=await post(foreign,f,p);assert z.status_code==303 and 'ok='not in z.headers.get('location','')and await D.counts()==before
    record('foreign-company-denied',family=f)
    for stage in('first','final'):
     for changes in({'berat_kg':'0'},{'jumlah_karung':'-1'}):
      field,value=next(iter(changes.items()))
      id,p=await body_for(c,f,stage);p[field]=value;before=await D.counts();os.environ[FLAG]='0'
      try:n=await post(c,f,p,id)
      finally:os.environ[FLAG]='1'
      z=await post(c,f,p,id);assert z.status_code==n.status_code==303 and 'err='in z.headers['location']and await D.counts()==before
      record('invalid-HTML-Native-response-parity',family=f,stage=stage,field=field)
  # Return supplier/customer are different master namespaces, even with generic supplier_id wire.
  from hmu_core import Supplier
  from app.models import Pelanggan
  async with B.Session()as db:
   db.add(Pelanggan(id=3,nama_pelanggan='Hanya pelanggan sintetis',kledo_contact_id=603));db.add(Supplier(id=4,nama_supplier='Hanya pemasok sintetis',kledo_contact_id=994));await db.commit()
  for f,bad,good in [('return_incoming',4,3),('return_outgoing',3,4)]:
   p=await payload(c,f,party=bad);before=await D.counts();z=await post(c,f,p);assert z.status_code==303 and 'err='in z.headers['location']and await D.counts()==before and await receipt(p['kunci'])is None
   p['supplier_id']=str(good);await saved(c,f,p);record('direction-specific-party-namespace-reject-and-correct',family=f)
  # A real concurrent PadiFlow relation wins under the existing ticket lock; no linked writer is executed.
  for f in FAMILIES:
   for stage in('draft','final'):
    id,p=await body_for(c,f,stage);before=await D.counts();snapshot=await D.V.raw(id)
    async with B.Session()as owner:
     await owner.execute(text('SELECT id FROM timbangan_transaksi WHERE id=:id FOR UPDATE'),{'id':id})
     job=asyncio.create_task(post(c,f,p,id))
     try:
      for _ in range(150):
       async with B.Session()as db:waiting=await db.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE wait_event_type='Lock'AND query LIKE '%to_jsonb(t)%FOR UPDATE%')"))
       if waiting:break
       await asyncio.sleep(.01)
      else:raise AssertionError('Return writer did not wait on canonical ticket lock')
      if f=='return_incoming':await owner.execute(text("INSERT INTO retur_rincian(timbangan_transaksi_id,muatan,input_by,wajib_manual)VALUES(:id,'[]'::json,1,false)"),{'id':id})
      else:await OUTGO.link_header(owner,id,id)
      await owner.commit();z=await job;assert z.status_code==409 and await D.counts()==before and await D.V.raw(id)==snapshot,(f,stage,z.status_code,z.text)
      class LegacySelected(Exception):pass
      rpc=rr._KLIEN.post;native=B.service._simpan_timbang_kedua_native
      async def no_rpc(*a,**kw):raise AssertionError('Linked scope must not dispatch plain return')
      async def legacy(*a,**kw):raise LegacySelected()
      rr._KLIEN.post=no_rpc;B.service._simpan_timbang_kedua_native=legacy
      try:
       try:await post(c,f,p,id);raise AssertionError('Expected existing Native linked selection')
       except LegacySelected:pass
       assert await D.counts()==before and await receipt(p['kunci'])is None
      finally:rr._KLIEN.post=rpc;B.service._simpan_timbang_kedua_native=native
     finally:
      if not job.done():job.cancel()
      async with B.Session()as db:
       await db.execute(text('DELETE FROM '+('retur_rincian WHERE timbangan_transaksi_id=:id'if f=='return_incoming'else'retur_supplier WHERE timbangan_transaksi_id=:id')),{'id':id});await db.commit()
    record('concurrent-linked-return-reject-under-lock-Native-selection-only',family=f,stage=stage)
  # Dispatcher must retain the #102 Native-compatible Titipan/Transfer floor.
  import mandiri_plain_entry as F
  for family in('jasa','transfer'):
   p=await F.payload(c,family);os.environ[F.FLAG]='0'
   try:
    id,z=await F.saved(c,family,p,native=True)
    for action in('sementara','selesai'):await F.saved(c,family,await F.second(c,id,action),id,native=True)
   finally:os.environ[F.FLAG]='1'
   before=await D.counts();z=await old_plain(family,p);assert z['id']==id and z['receipt']and await D.counts()==before
   record('Native-Mandiri-floor102-whole-loop-and-exact102-replay',family=family)

async def browser():
 from playwright.async_api import async_playwright,expect
 async def fallback(page):
  await page.wait_for_load_state('networkidle');links=page.locator('noscript a')
  if await links.count():await links.first.click();await page.wait_for_load_state('networkidle')
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width in(390,1280):
     for f in('return_incoming','return_outgoing'):
      ctx=await browser.new_context(viewport={'width':width,'height':844},java_script_enabled=False,reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
      await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort());page=await ctx.new_page();label=f'{f}-{width}-plain';old=rr._KLIEN.post;lost_stage='first'if f=='return_incoming'and width==390 else'draft'if f=='return_outgoing'and width==1280 else None
      async def lost(*a,**kw):
       z=await old(*a,**kw)
       if a[0]in('/api/v1/retur-masuk/simpan-pertama','/api/v1/retur-keluar/simpan-pertama','/api/v1/timbang-kedua/simpan'):
        assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic browser ACK lost')
       return z
      try:
       await page.goto(origin+path(f)+'?mode=native')
       for d in await page.locator('form[data-simpan-luring] details').all():
        if not await d.get_attribute('open'):await d.locator('summary').first.click()
       await page.locator('select[name=supplier_id]').select_option('1')
       for n,v in[('berat_kg','15000'if f=='return_incoming'else'5000'),('jumlah_karung','200'),('nama_sopir',D.ALIAS if width==1280 else D.newname()),('nomor_polisi',D.N.plate()),('waktu',V.F.STAMP),('berat_acuan_kg','10000')]:
        field=page.locator('[name='+n+']')
        if await field.count():await field.fill(v)
       key=await page.locator('[name=kunci]').input_value();await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True)
       if lost_stage=='first':rr._KLIEN.post=lost
       async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path(f))as pending:await page.locator('form[data-simpan-luring] button[type=submit]').click()
       z=await pending.value;assert not z.request.headers.get('x-timbangan-kiriman')
       if lost_stage=='first':
        assert z.status==503;await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==key
        before=await D.counts();rr._KLIEN.post=old;await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await D.counts()==before
       else:assert z.status==303 and z.headers.get('x-teraflow-plain-return-writer')=='laravel-rust'
       await page.wait_for_url('**/timbangan/transaksi/**');id=P.ident(await receipt(key));await fallback(page)
       await page.goto(origin+'/timbangan/tiket?mode=native');link=page.locator(f'a[href="/timbangan/tiket/{id}"]').first;await expect(link).to_be_visible();await link.click();await fallback(page)
       await page.locator('[name=berat_kg]').fill('5000'if f=='return_incoming'else'15000');draftkey=await page.locator('[name=kunci]').input_value();assert await page.locator('[name=native_receipt_proof]').count()==1
       if lost_stage=='draft':rr._KLIEN.post=lost
       async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value=sementara]').click()
       z=await pending.value
       if lost_stage=='draft':
        assert z.status==503;await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==draftkey
        before=await D.counts();rr._KLIEN.post=old;await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await D.counts()==before
       else:assert z.status==303
       await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=*');await fallback(page);await expect(page.locator('form[data-simpan-luring]')).to_be_visible();await page.screenshot(path=str(OUT/(label+'-draft.png')),full_page=True)
       await page.locator('button[value=selesai]').click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await fallback(page)
       s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and float(s['tara_lain_kg'])==0 and float(s['berat_barang_kg'])==10000 and all(s['audits'].count(a)==1 for a in('SIMPAN_TIMBANG_1','SIMPAN_SEMENTARA','SIMPAN_TIMBANG_2'))
       await page.screenshot(path=str(OUT/(label+'-detail.png')),full_page=True);await page.goto(origin+'/timbangan/transaksi?mode=native');await expect(page.locator(f'a[href^="/timbangan/transaksi/{id}"]').first).to_be_visible();await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True)
       async with httpx.AsyncClient(base_url=origin,trust_env=False)as client:
        A.auth(client);cancelid,first,_=await new(client,f)
       await page.goto(origin+f'/timbangan/tiket/{cancelid}?mode=native');await fallback(page)
       await page.locator('details.tk-actions>summary').click();await page.get_by_text('Hapus tiket ini',exact=False).first.click()
       cancel=page.locator(f'form[action="/timbangan/transaksi/{cancelid}/batal"]');await cancel.locator('[name=alasan]').fill('Pembatalan fixture sintetis')
       await cancel.get_by_role('button',name='Hapus tiket',exact=True).click();await page.wait_for_url('**/timbangan/transaksi/'+str(cancelid)+'?ok=*')
       assert(await D.V.raw(cancelid))['ticket']['status_transaksi']=='VOID'
       await page.screenshot(path=str(OUT/(label+'-cancel.png')),full_page=True)
       record('operator-nojs-plain-first-active-draft-final-detail-history',family=f,width=width,lost_stage=lost_stage)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:rr._KLIEN.post=old;await ctx.close()
   finally:await browser.close()


async def recovery():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 for f,ui,width in [('return_incoming','react',1280),('return_outgoing','native',390)]:
  mode=f
  os.environ['TERAFLOW_REACT_RETUR_MASUK']='1'if ui=='react'else'0'
  os.environ['TERAFLOW_REACT_RETUR_KELUAR']='1'if ui=='react'else'0'
  D.N.ui_flags(ui);sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old102-{mode}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/return_plain_legacy.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'LEGACY_SOURCE':'102'},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='eb049291cbd337cc26ab0d6472f16cb6ad590b25';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact102 fixture not ready')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await IN.context(browser,origin,width)
    page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     key=await source(f).prepare(page,origin,'alias',True,ui)
     for name,value in [('waktu',V.F.STAMP)]:await page.locator('[name='+name+']').fill(value)
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await D.counts();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type=submit]').click()
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
     pending=(await page.evaluate('window.timbanganLuring.antrean()'))[0];assert pending['kunci']==key and await D.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None
     server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path(f))as posted:
      await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await posted.value;assert z.status==200 and z.headers.get('x-teraflow-plain-return-writer')is None
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
     assert await page.evaluate('window.__fixtureDocument')==doc;answer=await receipt(key);id=P.ident(answer);counts=await D.counts()
     # Replay the exact bytes/headers captured from the actual old document.
     request=z.request;headers={k:v for k,v in(await request.all_headers()).items()if k in ('content-type','x-timbangan-kiriman','x-timbangan-akun','x-timbangan-waktu','x-timbangan-luring')}
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
      A.auth(c);retry=await c.post(path(f),content=request.post_data,headers=headers);assert retry.status_code==200 and retry.json()==answer and await D.counts()==counts
     await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     await source(f).finish_ui(page,origin,id,ui)
     s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==1 and not errors,errors
     await page.screenshot(path=str(OUT/f'old102-{mode}-{ui}-{width}-history.png'),full_page=True)
     record('exact102-offline-old-tab-same-document-cutover-replay-full-loop',family=f,ui=ui,width=width)
    except Exception:
     await page.screenshot(path=str(OUT/f'old102-{mode}-failure.png'),full_page=True);(OUT/f'old102-{mode}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await asyncio.wait_for(task,12)
   sock.close();log.close()


async def cancellation():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1))
   for f in FAMILIES:
    for stage in('first','draft','finished'):
     id,p,_=await new(c,f);bodies=[(p,None)]
     if stage!='first':
      for action in(('sementara',)if stage=='draft'else('sementara','selesai')):
       body=await second(c,id,action);await saved(c,f,body,id);bodies.append((body,id))
     physical=(await D.V.raw(id))['ticket'];before=await D.counts();route=f'/timbangan/transaksi/{id}/batal';reason=dict(alasan='Pembatalan fixture sintetis')
     if stage=='finished':
      z=await c.post(route,data=reason);assert z.status_code==303 and 'err='in z.headers['location']and await D.counts()==before
      z=await admin.post(route,data=reason)
     else:z=await c.post(route,data=reason)
     assert z.status_code==303 and 'ok='in z.headers['location'];raw=await D.V.raw(id);t=raw['ticket'];assert t['status_transaksi']=='VOID'and t['void_oleh_id']==(102 if stage=='finished'else 101)
     assert all(t[k]==physical[k]for k in('id','kode','timbang1_kg','timbang1_waktu','timbang2_kg','tara_lain_kg','aturan_snapshot','netto_timbangan_kg','berat_barang_kg'))
     assert sum(a['aksi']=='VOID'for a in raw['audits'])==1;before=await D.counts()
     for body,target in bodies:
      assert V.ident(await post(c,f,body,target))==id and await D.counts()==before and await D.V.raw(id)==raw
     z=await c.get(f'/timbangan/transaksi/{id}/cetak');assert z.status_code==303 and 'err='in z.headers['location']and await D.counts()==before
     record('cancel-existing-rule-original-weights-and-receipt-replay-no-resurrection',family=f,stage=stage,void_by=t['void_oleh_id'])
  assert await D.outside()==protected;record('cancel-no-PF-stock-order-side-effects')

async def safety():
 await edges();await cancellation()

async def main():
 from app.timbangan import klien_produksi
 old=klien_produksi._minta;writes=[]
 async def boundary(method,*a,**kw):
  if method!='GET':writes.append(method);raise AssertionError('No PF business writes in manual returns')
  return await old(method,*a,**kw)
 klien_produksi._minta=boundary
 try:
  await __import__('transfer_identity_entry').seed()if os.getenv('SAVE_PHASE')in('edges','safety')else await D.seed()
  from hmu_core import Supplier
  async with B.Session()as db:
   db.add(Supplier(id=2,nama_supplier='Pemasok kedua sintetis',kledo_contact_id=992))
   await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai) VALUES('identitas_perusahaan',:v) ON CONFLICT(kunci)DO UPDATE SET nilai=excluded.nilai"),{'v':json.dumps(dict(nama='Perusahaan sintetis '+str(C),alamat='Alamat fixture',telepon='',email='',website='',logo=''))});await db.commit()
  await rr.mulai();assert rr._KEMAMPUAN.get('first_return_incoming_plain_v1')
  await globals()[os.getenv('SAVE_PHASE','api')]();assert not writes
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest(),production=False),indent=2))
 finally:klien_produksi._minta=old;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
