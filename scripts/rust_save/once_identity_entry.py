"""Synthetic-only complete SEKALI identity unit; no live transactions."""
import os,sys,asyncio,json,uuid,hashlib,socket
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
import httpx
from sqlalchemy import text
import driver_identity_entry as D
import bebas_once_entry as O
B,A,P,V,E,X,J,Z=D.B,D.A,D.P,D.V,D.E,D.X,D.J,D.Z
ROOT,OUT,C,Session,rr,T=D.ROOT,D.OUT,D.C,D.Session,D.rr,D.T
FLAG='TERAFLOW_RUST_BEBAS_SEKALI_IDENTITAS';BASE='TERAFLOW_RUST_SIMPAN_BEBAS_SEKALI';ENDPOINT='/api/v1/jasa-timbang/simpan-sekali';PATH=O.PATH;results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,outcome='IN_PROGRESS',cases=results,production=False),indent=2))
async def payload(c,driver='new',vehicle='new',customer=1,**opts):
 name=D.PRIMARY if driver=='stored-primary'else'Sopir sintetis'if driver=='stored'else D.ALIAS if driver=='alias'else D.newname();plate='W 123 UJ'if vehicle=='stored'else D.N.plate()if vehicle=='new'else''
 return await O.payload(c,nama_sopir=opts.pop('nama_sopir',name),nomor_polisi=opts.pop('nomor_polisi',plate),supplier_id=str(customer),**opts)
async def post(c,p,actor=101,**headers):return await c.post(PATH,data=p,headers=A.headers(p,**{'x-timbangan-akun':str(actor),**headers}))
counts=D.counts
async def state(id,name,plate):
 from app.timbangan.sopir import normalisasi_nama
 from app.timbangan import service
 raw=await V.raw(id);t=raw['ticket'];plate=service._format_nopol(plate)if plate else None
 assert t['arah']==t['jenis_kode']=='BEBAS'and t['cara_timbang']=='SEKALI'and t['status_tiket']=='SELESAI'and t['status_transaksi']=='AKTIF'and not t['jasa']and t['jasa_id']is None and t['supplier_id']is None
 assert t['nama_sopir']==name and t['nomor_polisi']==plate and t['timbang2_kg']is None and t['timbang2_waktu']is None and t['timbang2_petugas_id']==t['timbang1_petugas_id']and not raw['steps']and len(raw['audits'])==1 and raw['audits'][0]['aksi']=='SIMPAN_TIMBANG_1'
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None);md=d['process']['metadata_domain'];assert md['nama_sopir']==name and md['kendaraan_id']==t['kendaraan_id']and md['nomor_polisi']==plate and d['process']['jenis_pemilik']=='pabrik'and d['process']['id_pemilik']is None
 async with Session()as db:
  assert await db.scalar(text('SELECT nama FROM timbangan_sopir WHERE kunci_nama=:k'),{'k':normalisasi_nama(name)[1]})==name
  if plate:assert await db.scalar(text('SELECT nomor_polisi FROM timbangan_kendaraan WHERE id=:id'),{'id':t['kendaraan_id']})==plate
  else:assert t['kendaraan_id']is None
 d['nama_sopir']=md['nama_sopir']='canonical-driver'
 if plate:d['nomor_polisi']=md['nomor_polisi']='canonical-plate';d['kendaraan_id']=md['kendaraan_id']='canonical-vehicle'
 d['audits']=[dict(aksi=a['aksi'],ringkasan=a['ringkasan'].replace(plate,'canonical-plate')if plate else a['ringkasan'],sesudah=json.loads(a['nilai_sesudah']))for a in raw['audits']];return d
async def rollback(id,p,answer):
 f=ROOT/'tools'/f'once-replay-{C}.json';f.write_text(json.dumps(dict(id=id,path=PATH,payload=p,answer=answer)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/once_identity_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release91-reader')});assert await child.wait()==0
 finally:f.unlink(missing_ok=True)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for driver in ['stored','new','alias']:
   for vehicle in ['none','stored','new']:
    p,q=await payload(c,driver,vehicle),await payload(c,driver,vehicle);q['waktu']=p['waktu'];before=await counts();os.environ[FLAG]='0';os.environ[BASE]='0';n=await post(c,p);os.environ[BASE]='1';os.environ[FLAG]='1';z=await post(c,q);assert n.status_code==z.status_code==200 and z.headers.get('x-teraflow-once-writer')=='laravel-rust',(driver,vehicle,n.text,z.text)
    names=[D.PRIMARY,D.PRIMARY]if driver=='alias'else[p['nama_sopir'],q['nama_sopir']];assert await state(P.ident(n.json()),names[0],p['nomor_polisi'])==await state(P.ident(z.json()),names[1],q['nomor_polisi']);after=await counts();assert after['drivers']==before['drivers']+(2 if driver=='new'else 0)and after['vehicles']==before['vehicles']+(2 if vehicle=='new'else 0)and after['aliases']==before['aliases'];before=await counts();assert(await post(c,q)).json()==z.json()and await counts()==before
    assert(await post(c,{**q,'nama_sopir':'Sopir berbeda sintetis'})).status_code==409 and await counts()==before;await rollback(P.ident(z.json()),q,z.json());assert await counts()==before;record('once-identity-native-rust-parity-replay-rollback91',driver=driver,vehicle=vehicle,one_completed_ticket_audit_receipt=True,no_second_measure=True)
  for opts in [{'jumlah_karung':'101','tara_lain_kg':'2.3456'},{'berat_kg':'5000.0005','tara_per_karung_kg':'0.12345'},{'tara_per_karung_kg':'0','tara_lain_kg':'0'}]:
   p,q=await payload(c,customer=2,**opts),await payload(c,customer=2,**opts);q['waktu']=p['waktu'];os.environ[BASE]='0';n=await post(c,p);os.environ[BASE]='1';z=await post(c,q);assert n.status_code==z.status_code==200,(n.text,z.text);assert await state(P.ident(n.json()),p['nama_sopir'],p['nomor_polisi'])==await state(P.ident(z.json()),q['nama_sopir'],q['nomor_polisi']);record('once-identity-rounding-karung-tara-stored-owner2-parity',input=opts)
  for driver,vehicle in [('new','new'),('alias','stored'),('new','none')]:
   p=await payload(c,driver,vehicle);before=await counts();zs=await asyncio.gather(*(post(c,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];after=await counts();assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+(driver=='new')and after['vehicles']==before['vehicles']+(vehicle=='new');record('once-identical-intent-four-parallel',driver=driver,vehicle=vehicle)
   p,q=await payload(c,driver,vehicle),await payload(c,driver,vehicle);q['nama_sopir']=p['nama_sopir'];q['nomor_polisi']=p['nomor_polisi'];q['waktu']=p['waktu'];before=await counts();zs=await asyncio.gather(post(c,p),post(c,q));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];ids=[P.ident(z.json())for z in zs];assert ids[0]!=ids[1];after=await counts();assert all(after[t]==before[t]+2 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+(driver=='new')and after['vehicles']==before['vehicles']+(vehicle=='new')
   for body,z in zip([p,q],zs):assert(await post(c,body)).json()==z.json()
   assert await counts()==after;record('once-two-valid-intents-same-identities-distinct-tickets',driver=driver,vehicle=vehicle)
   p=await payload(c,driver,vehicle);old=rr._KLIEN.post;native=B.service._simpan_timbang_pertama_native
   async def forbidden(*a,**kw):raise AssertionError('No Native fallback after dispatch')
   async def lost(*a,**kw):
    z=await old(*a,**kw)
    if a[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic once identity committed ACK lost')
    return z
   rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbidden
   try:z=await post(c,p);assert z.status_code==503,z.text
   finally:rr._KLIEN.post=old
   after=await counts()
   try:z=await post(c,p);assert z.status_code==200 and await counts()==after
   finally:B.service._simpan_timbang_pertama_native=native
   record('once-identities-ACK-loss-same-receipt-no-fallback',driver=driver,vehicle=vehicle)
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));p,q=await payload(c),await payload(admin);q['nama_sopir']=p['nama_sopir'].upper();q['nomor_polisi']=p['nomor_polisi'];before=await counts();zs=await asyncio.gather(post(c,p),post(admin,q,102));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];after=await counts();assert after['drivers']==before['drivers']+1 and after['vehicles']==before['vehicles']+1 and all(after[t]==before[t]+2 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman']);raw=[(await V.raw(P.ident(z.json())))['ticket']for z in zs];assert raw[0]['nama_sopir']==raw[1]['nama_sopir']and raw[0]['kendaraan_id']==raw[1]['kendaraan_id'];assert(await post(admin,p,102)).status_code==403 and await counts()==after;record('once-two-real-actors-shared-master-separate-owned-receipts')
  assert await D.outside()==protected;record('once-all-unrelated-alias-stock-orders-PF-receipts-unchanged',tables=len(protected))

async def gates():
 import base64,hmac
 from app.timbangan.barang_masuk.write import driver_identity as DI
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  if not(C==41 and os.getenv('GATE_RESUME')):
   for driver,vehicle in [('new','new'),('alias','none'),('stored','stored')]:
    for gate in ['flag','capability','old91']:
     p=await payload(c,driver,vehicle);caps=dict(rr._KEMAMPUAN);old=rr._KLIEN.post;calls=[];binary=os.environ['TERAFLOW_RUST_BIN']
     if gate=='flag':os.environ[FLAG]='0'
     elif gate=='capability':rr._KEMAMPUAN.pop('first_bebas_once_identity_v1',None)
     else:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release91-reader');await rr.mulai();old=rr._KLIEN.post
     async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
     rr._KLIEN.post=spy
     try:z=await post(c,p);assert z.status_code==200 and not calls and z.headers.get('x-teraflow-once-writer')is None,z.text
     finally:
      rr._KLIEN.post=old;os.environ[FLAG]='1';rr._KEMAMPUAN=caps
      if gate=='old91':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
     record('once-identities-select-Native-before-dispatch',driver=driver,vehicle=vehicle,condition=gate)
   for flag in [DI.FLAG,'TERAFLOW_RUST_FIRST_NEW_VEHICLE','privilege']:
    p=await payload(c);old=rr._KLIEN.post;calls=[];priv=DI.PRIVILEGE
    if flag=='privilege':DI.PRIVILEGE='SELECT false'
    else:os.environ[flag]='0'
    async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
    rr._KLIEN.post=spy
    try:z=await post(c,p);assert z.status_code==200 and not calls,z.text
    finally:rr._KLIEN.post=old;DI.PRIVILEGE=priv;os.environ[flag]='1'if flag!='privilege'else os.environ.get(flag,'')
    record('once-reuses-existing-identity-fallback-gate',condition=flag)
   for flag in [FLAG,DI.FLAG,'TERAFLOW_RUST_FIRST_NEW_VEHICLE']:
    p=await payload(c);before=await counts();numbers=await P.numbers();await rr.tutup();os.environ[flag]='0';await rr.mulai();os.environ[flag]='1'
    try:z=await post(c,p);assert z.status_code==409 and await counts()==before and await P.numbers()==numbers,z.text
    finally:await rr.tutup();await rr.mulai()
    z=await post(c,p);assert z.status_code==200;after=await counts();os.environ[flag]='0'
    try:assert(await post(c,p)).json()==z.json()and await counts()==after
    finally:os.environ[flag]='1'
    record('once-backend-flag-off-no-partial-write-receipt-replay',flag=flag)
  for change in [{'nama_sopir':'LAIN-LAIN'},{'nama_sopir':'—'},{'nama_sopir':'x'*101},{'nomor_polisi':'BAD'},{'berat_kg':'0'},{'jumlah_karung':'0'},{'jumlah_karung':'1,5'},{'tara_lain_kg':'-1'},{'berat_kg':'nan'}]:
   if C==41 and os.getenv('GATE_RESUME')and change!={'berat_kg':'nan'}:continue
   p=await payload(c,**change);before=await counts();numbers=await P.numbers();z=await post(c,p);expected=422;assert z.status_code==expected and await counts()==before and await P.numbers()==numbers,(change,z.status_code,z.text)
   if change=={'berat_kg':'nan'}:
    f=ROOT/'tools'/f'once-negative-{C}.json';f.write_text(json.dumps(dict(path=PATH,payload=p,expected_status=422,expected_json=z.json())))
    try:
     child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/once_identity_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release91-reader'),'TERAFLOW_RUST_SIMPAN_BEBAS_SEKALI':'0'});assert await child.wait()==0 and await counts()==before and await P.numbers()==numbers
    finally:f.unlink(missing_ok=True)
   record('once-invalid-identity-or-weight-before-write',input={k:v[:20]for k,v in change.items()},http=expected,canonical_parser_rejection=change=={'berat_kg':'nan'})
  for condition in ['foreign-company','access','customer','kind','vehicle','driver','alias-retarget','alias-delete','alias-added','config']:
   p=await payload(c,'alias'if condition.startswith('alias-')and condition!='alias-added'else'stored'if condition=='driver'else'new','stored'if condition=='vehicle'else'new',**({'nama_sopir':'sopir sintetis'}if condition=='driver'else{}));old=rr._KLIEN.post;observed=[];numbers=await P.numbers();key=p['nama_sopir'].casefold()
   async with Session()as db:kindname=await db.scalar(text("SELECT nama FROM timbangan_jenis WHERE kode='BEBAS'"))
   async def stale(*a,**kw):
    if a[0]==ENDPOINT:
     if condition=='foreign-company':
      h=dict(kw['headers']);raw=h['x-riwayat-proof'];claims=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claims['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claims,separators=(',',':')).encode()).decode().rstrip('=');h['x-riwayat-proof']=raw;h['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=h
     else:
      sql={'access':f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",'customer':"UPDATE pelanggan SET nama_pelanggan='Pemilik berubah' WHERE id=1",'kind':"UPDATE timbangan_jenis SET nama='Jenis berubah' WHERE kode='BEBAS'",'vehicle':"UPDATE timbangan_kendaraan SET catatan='Catatan berubah' WHERE id=920",'driver':"UPDATE timbangan_sopir SET nama='Sopir berubah' WHERE id=910",'alias-retarget':"UPDATE timbangan_sopir_alias SET sopir_id=913 WHERE kunci_nama=:k",'alias-delete':"DELETE FROM timbangan_sopir_alias WHERE kunci_nama=:k",'alias-added':"INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) VALUES(:k,'Alias baru sintetis',911)",'config':"INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_jembatan_kg','9000')"}[condition]
      async with Session()as db:await db.execute(text(sql),{'k':key});await db.commit()
     observed.append(await counts())
    return await old(*a,**kw)
   rr._KLIEN.post=stale
   try:z=await post(c,p);assert z.status_code==(403 if condition in ['foreign-company','access']else 409)and observed and await counts()==observed[0]and await P.numbers()==numbers,(condition,z.status_code,z.text)
   finally:
    rr._KLIEN.post=old
    async with Session()as db:
     await db.execute(text(f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'"));await db.execute(text("UPDATE pelanggan SET nama_pelanggan='Pemilik sintetis 1' WHERE id=1"));await db.execute(text("UPDATE timbangan_jenis SET nama=:n WHERE kode='BEBAS'"),{'n':kindname});await db.execute(text("UPDATE timbangan_sopir SET nama='Sopir sintetis' WHERE id=910"));await db.execute(text("UPDATE timbangan_kendaraan SET catatan='Armada sintetis tersimpan' WHERE id=920"));await db.execute(text("DELETE FROM timbangan_config WHERE kunci='kapasitas_jembatan_kg'"))
     if condition.startswith('alias-'):
      await db.execute(text('DELETE FROM timbangan_sopir_alias WHERE kunci_nama=:k'),{'k':key})
      if condition!='alias-added':await db.execute(text('INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) VALUES(:k,:n,911)'),{'k':key,'n':D.ALIAS})
     await db.commit()
   assert(await post(c,p)).status_code==200;record('once-stale-identity-master-scope-rejected-atomically',condition=condition)
  for table,event in [('timbangan_muatan','INSERT'),('timbangan_audit','INSERT'),('proses_terpadu','INSERT'),('timbangan_kiriman','UPDATE')]:
   p=await payload(c);before=await counts();numbers=await P.numbers()
   async with Session()as db:await db.execute(text("CREATE FUNCTION fixture_once_fail() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'synthetic rollback'; END$$"));await db.execute(text(f'CREATE TRIGGER fixture_once_fail BEFORE {event} ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_once_fail()'));await db.commit()
   try:z=await post(c,p);assert z.status_code==503 and await counts()==before and await P.numbers()==numbers,z.text
   finally:
    async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_once_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_once_fail()'));await db.commit()
   assert(await post(c,p)).status_code==200;record('once-all-masters-ticket-final-audit-receipt-rollback',fault=table)
async def edges():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));p=await payload(c);before=await counts();zs=await asyncio.gather(post(c,p),post(admin,p,102));assert sorted(z.status_code for z in zs)==[200,403];after=await counts();assert all(after[t]==before[t]+1 for t in ['drivers','vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman']);record('once-same-key-two-actors-one-owner-one-completed-ticket')
  p=await payload(c);old=rr._KLIEN.post;ran=False
  async def winner(*a,**kw):
   nonlocal ran
   if a[0]==ENDPOINT and not ran:
    ran=True
    from app.timbangan.sopir import nama_utama
    from app.timbangan.models import TimbanganKendaraan
    async with Session()as db:assert await nama_utama(db,p['nama_sopir'].upper())==p['nama_sopir'].upper();db.add(TimbanganKendaraan(nomor_polisi=p['nomor_polisi'],status='nonaktif',catatan='Metadata pemenang sintetis'));await db.commit()
   return await old(*a,**kw)
  rr._KLIEN.post=winner
  try:z=await post(c,p);assert z.status_code==200,z.text
  finally:rr._KLIEN.post=old
  await state(P.ident(z.json()),p['nama_sopir'].upper(),p['nomor_polisi'])
  async with Session()as db:r=json.loads(await db.scalar(text('SELECT to_jsonb(v)::text FROM timbangan_kendaraan v WHERE nomor_polisi=:p'),{'p':p['nomor_polisi']}));assert r['status']=='nonaktif'and r['catatan']=='Metadata pemenang sintetis'
  record('once-concurrent-registrar-preserves-name-and-vehicle-metadata')
  for identity in ['new','alias']:
   p=await payload(c,identity);before=await counts();old=rr._KLIEN.post;ran=False
   async def native_wins(*a,**kw):
    nonlocal ran
    if a[0]==ENDPOINT and not ran:
     ran=True;os.environ[BASE]='0'
     try:w=await post(c,p);assert w.status_code==200,w.text
     finally:os.environ[BASE]='1'
     from app.timbangan.jasa_timbang.write.writer import proof
     plan=json.loads(kw['json']['payload']);kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
    return await old(*a,**kw)
   rr._KLIEN.post=native_wins
   try:z=await post(c,p);assert z.status_code==200,z.text
   finally:rr._KLIEN.post=old
   after=await counts();assert all(after[t]==before[t]+1 for t in ['vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+(identity=='new');record('once-Native-wins-after-preflight-one-receipt',identity=identity)
  p=await payload(c,'alias');z=await post(c,p);id=P.ident(z.json());initial=await V.raw(id)
  async with Session()as db:await db.execute(text('UPDATE timbangan_sopir_alias SET sopir_id=913 WHERE kunci_nama=:k'),{'k':D.ALIAS.casefold()});await db.commit()
  try:
   before=await counts();assert(await post(c,p)).json()==z.json()and await V.raw(id)==initial and await counts()==before;q=await payload(c,'alias');w=await post(c,q);assert w.status_code==200 and(await V.raw(P.ident(w.json())))['ticket']['nama_sopir']=='Sopir Lain sintetis';record('once-later-alias-change-keeps-original-completed-ticket')
  finally:
   async with Session()as db:await db.execute(text('UPDATE timbangan_sopir_alias SET sopir_id=911 WHERE kunci_nama=:k'),{'k':D.ALIAS.casefold()});await db.commit()
  for a,b,same in [('Ｓｏｐｉｒ Straße sintetis','SOPIR STRASSE SINTETIS',True),('Sopir Ari sintetis','Sopir Arif sintetis',False)]:
   before=await counts();ids=[]
   for name in [a,b]:p=await payload(c,vehicle='none',nama_sopir=name);z=await post(c,p);assert z.status_code==200,z.text;ids.append(P.ident(z.json()))
   raw=[(await V.raw(i))['ticket']for i in ids];assert(raw[0]['nama_sopir']==raw[1]['nama_sopir'])is same and(await counts())['drivers']==before['drivers']+(1 if same else 2);record('once-unicode-normalization-without-fuzzy-merge',same_key=same)
  for mode in ['no-queue','legacy-basic','two-weigh']:
   old=rr._KLIEN.post;calls=[]
   async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
   rr._KLIEN.post=spy;os.environ[FLAG]='0'
   try:
    if mode=='no-queue':p=await payload(c);z=await c.post(PATH,data=p);assert z.status_code==303 and not calls
    elif mode=='legacy-basic':p=await payload(c,'stored','none');z=await post(c,p);assert z.status_code==200 and calls==[ENDPOINT]
    else:p=await Z.payload(c,'BEBAS');z=await Z.post(c,'BEBAS',p);assert z.status_code==200 and z.headers.get('x-teraflow-bebas-two-first-writer')=='laravel-rust'and ENDPOINT not in calls
   finally:rr._KLIEN.post=old;os.environ[FLAG]='1'
   record('once-identity-extension-keeps-other-scope',branch=mode)
  p=await payload(c);q=await Z.payload(c,'BEBAS');zs=await asyncio.gather(post(c,p),Z.post(c,'BEBAS',q));assert all(z.status_code==200 for z in zs);raw=[(await V.raw(P.ident(z.json())))['ticket']for z in zs];assert raw[0]['kode']!=raw[1]['kode']and raw[0]['status_tiket']=='SELESAI'and raw[1]['status_tiket']=='TERBUKA';record('once-two-weigh-parallel-share-unique-BBS-series')
  async with Session()as db:await db.execute(text("UPDATE timbangan_nomor SET n=999 WHERE awalan='BBS' AND perangkat='P1'"));await db.commit()
  ps=[await payload(c),await payload(c)];zs=await asyncio.gather(*(post(c,p)for p in ps));assert all(z.status_code==200 for z in zs);codes=[(await V.raw(P.ident(z.json())))['ticket']['kode']for z in zs];assert len(set(codes))==2 and any(s.endswith('-1000')for s in codes)and any(s.endswith('-1001')for s in codes);record('once-two-valid-intents-number-boundary-999')
async def health_gate():
 from starlette.responses import Response
 from app.timbangan.main import health
 for gate in ['ready','flag','capability']:
  caps=dict(rr._KEMAMPUAN)
  if gate=='flag':os.environ[FLAG]='0'
  elif gate=='capability':rr._KEMAMPUAN.pop('first_bebas_once_identity_v1',None)
  try:
   r=Response();d=await health(r);assert d['status']=='ok'and d['skema']['selaras'];expected='laravel-rust-ready'if gate=='ready'else'native';assert r.headers['x-teraflow-once-identity-writer']==expected;assert r.headers['x-teraflow-bebas-once-writer']=='laravel-rust-ready';record('once-identity-health-does-not-disable-legacy-once',condition=gate,header=expected)
  finally:os.environ[FLAG]='1';rr._KEMAMPUAN=caps


async def prepare_ui(page,origin,mode,driver='new',vehicle='new'):
 key=await O.browser_prepare(page,origin,mode);name=D.ALIAS if driver=='alias'else'Sopir sintetis'if driver=='stored'else D.newname();plate=D.N.plate()if vehicle=='new'else'W 123 UJ'if vehicle=='stored'else''
 await page.locator('[name="nomor_polisi"]').fill(plate);await page.locator('[name="nama_sopir"]').fill(name);return key,name,plate,D.PRIMARY if driver=='alias'else name
async def detail_history(page,origin,id,key,name,plate):
 from playwright.async_api import expect
 await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await expect(page.locator('#pembuka')).not_to_be_visible();await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await state(id,name,plate)
 await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);await page.goto(origin+'/timbangan/tiket');await expect(page.locator(f'a[href="/timbangan/tiket/{id}"]')).to_have_count(0)
 async with Session()as db:assert(await db.get(T,id)).kunci_kiriman==key
async def browser():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for driver,vehicle in [('new','new'),('alias','stored'),('new','none'),('stored','new')]:
     for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
      index+=1
      if index<=int(os.getenv('UI_SKIP','0')):continue
      D.N.ui_flags(mode);ctx=await J.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=driver+'-'+vehicle+'-'+mode+'-'+str(width)
      try:
       key,raw,plate,name=await prepare_ui(page,origin,mode,driver,vehicle);await page.screenshot(path=str(OUT/(label+'-form.png')),full_page=True);before=await counts()
       async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
       z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-once-writer')=='laravel-rust';id=P.ident(answer);after=await counts();assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+(driver=='new')and after['vehicles']==before['vehicles']+(vehicle=='new');await detail_history(page,origin,id,key,name,plate);await page.screenshot(path=str(OUT/(label+'-active-absent.png')),full_page=True);assert not errors,errors;record('once-identity-operator-form-save-finish-detail-history',driver=driver,vehicle=vehicle,mode=mode,width=width,one_final_ticket_audit_receipt=True)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:await ctx.close()
    # Both independent first forms exist before either save; neither preview allocates a number.
    D.N.ui_flags('react');contexts=[await J.context(b,origin,390)for _ in range(2)];pages=[await c.new_page()for c in contexts]
    try:
     forms=[await prepare_ui(p,origin,'react')for p in pages];keys=[f[0]for f in forms];assert keys[0]!=keys[1];raw,plate=forms[0][1:3]
     await pages[1].locator('[name="nama_sopir"]').fill(raw);await pages[1].locator('[name="nomor_polisi"]').fill(plate);stamp=await pages[0].locator('[name="waktu"]').input_value();await pages[1].locator('[name="waktu"]').fill(stamp);before=await counts();responses=[]
     for page in pages:
      async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
      responses.append(await pending.value)
     assert all(z.status==200 for z in responses);answers=[await E.saved_answer(k)for k in keys];ids=[P.ident(a)for a in answers];assert ids[0]!=ids[1];rows=[(await V.raw(i))['ticket']for i in ids];assert rows[0]['kode']!=rows[1]['kode'];after=await counts();assert all(after[t]==before[t]+2 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+1 and after['vehicles']==before['vehicles']+1
     async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
      A.auth(c)
      for z,answer in zip(responses,answers):
       request=z.request;h=await request.all_headers();keep={k:v for k,v in h.items()if k in ['content-type','x-timbangan-kiriman','x-timbangan-akun','x-timbangan-waktu','x-timbangan-luring']};retry=await c.post(PATH,content=request.post_data_buffer,headers=keep);assert retry.status_code==200 and retry.json()==answer
     assert await counts()==after;record('two-independent-once-forms-before-save-distinct-numbers-replay-own-receipt',width=390,one_master_each=True,tickets=2,no_third_ticket=True)
    finally:
     for c in contexts:await c.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def build():return {'commit':'once-candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 for driver,vehicle,mode,width in [('new','new','native',390),('alias','none','react',1280),('stored','new','react',390),('new','stored','native',1280)]:
  D.N.ui_flags(mode);sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;label=driver+'-'+vehicle+'-'+mode;log=(OUT/(label+'-old91.log')).open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/once_identity_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release91-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='c939ebd9b79901092b427fae99ebec124f1a5396';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact91 fixture server did not start')
   async with async_playwright()as pw:
    b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await J.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     key,raw,plate,name=await prepare_ui(page,origin,mode,driver,vehicle);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type="submit"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get('x-teraflow-once-writer')=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc;after=await counts();assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+(driver=='new')and after['vehicles']==before['vehicles']+(vehicle=='new');await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await detail_history(page,origin,P.ident(answer),key,name,plate);record('once-exact91-old-queue-same-tab-cutover-final-ticket',driver=driver,vehicle=vehicle,mode=mode,width=width,same_document_origin_key=True)
    finally:await ctx.close();await b.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()
 D.N.ui_flags('react')
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await J.context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());old=rr._KLIEN.post
   try:
    key,raw,plate,name=await prepare_ui(page,origin,'react');before=await counts()
    async def lost(*a,**kw):
     z=await old(*a,**kw)
     if a[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic once identity ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    assert(await pending.value).status==503;rr._KLIEN.post=old;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();after=await counts();assert all(after[t]==before[t]+1 for t in ['drivers','vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+PATH)as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    assert(await pending.value).status==200 and await counts()==after;answer=await E.saved_answer(key);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await detail_history(page,origin,P.ident(answer),key,name,plate);record('once-mobile-ACK-retry-one-completed-ticket',width=390)
   finally:rr._KLIEN.post=old;await ctx.close();await b.close()


async def parser_delta():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for field in ['berat_kg','tara_lain_kg','tara_per_karung_kg']:
   for value in ['nan','inf','bukan-angka']:
    p=await payload(c,**{field:value});before=await counts();numbers=await P.numbers();old=rr._KLIEN.post;calls=[]
    async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
    rr._KLIEN.post=spy
    try:z=await post(c,p);assert z.status_code==422 and z.json()['kunci']==p['kunci']and z.json()['tersimpan']is False and not calls and await counts()==before and await P.numbers()==numbers,(field,value,z.status_code,z.text)
    finally:rr._KLIEN.post=old
    p[field]='5000'if field=='berat_kg'else'1';z=await post(c,p);assert z.status_code==200,z.text;record('once-parser-reject-before-dispatch-correct-same-uncommitted-key',field=field,input=value)

async def main():
 from app.timbangan import klien_produksi
 old=klien_produksi._minta;writes=[];reads=[]
 async def boundary(*a,**kw):
  if a[0]=='GET':assert not klien_produksi.terkonfigurasi();reads.append(a[1]);return await old(*a,**kw)
  writes.append(a[0]);raise AssertionError('No PadiFlow mutation in once identity scope')
 klien_produksi._minta=boundary
 try:
  await D.seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_bebas_once_identity_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='transactions':await transactions()
  elif phase=='gates':await gates()
  elif phase=='edges':await edges()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  elif phase=='parser':await parser_delta()
  elif phase=='health':await health_gate()
  else:raise AssertionError('Unknown targeted phase')
  assert not writes;record('no-padiflow-write',count=0,unconfigured_read_attempts=len(reads));(OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:klien_produksi._minta=old;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
