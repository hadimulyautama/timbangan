"""Synthetic-only driver registration and confirmed-alias transaction delta."""
import os,sys,asyncio,json,uuid,hashlib,copy,socket
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
import httpx
from sqlalchemy import text
import new_vehicle_entry as N
B,A,P,V,E,X,J,Z=N.B,N.A,N.P,N.V,N.E,N.X,N.J,N.Z
ROOT,OUT,C,Session,rr,T=N.ROOT,N.OUT,N.C,N.Session,N.rr,N.T
FLAG='TERAFLOW_RUST_FIRST_DRIVER_IDENTITY';F=N.FAMILIES;results=[];serial=0
ALIAS='Alias sintetis';PRIMARY='Sopir Utama sintetis'
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
def newname():
 global serial
 serial+=1;return f'Sopir Baru sintetis {serial}'
async def seed():
 await X.seed()
 from app.timbangan.models import TimbanganSopir,TimbanganSopirAlias
 from app.timbangan.sopir import normalisasi_nama
 async with Session()as db:
  for id,name in [(911,PRIMARY),(912,ALIAS),(913,'Sopir Lain sintetis')]:db.add(TimbanganSopir(id=id,nama=name,kunci_nama=normalisasi_nama(name)[1]))
  await db.flush();db.add(TimbanganSopirAlias(kunci_nama=normalisasi_nama(ALIAS)[1],nama=ALIAS,sopir_id=911));await db.commit()
async def payload(c,f,k,mode='new',**opts):return await F[f][0].payload(c,k,nama_sopir=opts.pop('nama_sopir',ALIAS if mode=='alias'else newname()),**opts)
async def post(c,f,k,p,actor=101,**headers):return await c.post(F[f][0].path(k),data=p,headers=A.headers(p,**{'x-timbangan-akun':str(actor),**headers}))
async def counts():
 d=await N.counts()
 async with Session()as db:d['drivers']=await db.scalar(text('SELECT count(*) FROM timbangan_sopir'));d['aliases']=await db.scalar(text('SELECT count(*) FROM timbangan_sopir_alias'))
 return d
async def outside():
 d=await N.outside();d.pop('timbangan_sopir');return d
async def state(id,name,plate='W 123 UJ'):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None);raw=await V.raw(id);t=raw['ticket'];assert t['nama_sopir']==name and t['nomor_polisi']==plate
 async with Session()as db:
  from app.timbangan.sopir import normalisasi_nama
  master=json.loads(await db.scalar(text('SELECT to_jsonb(s)::text FROM timbangan_sopir s WHERE kunci_nama=:k'),{'k':normalisasi_nama(name)[1]}));assert master['nama']==name and master['created_at']
 md=d['process']['metadata_domain'];assert md['nama_sopir']==name and md['nomor_polisi']==plate and md['kendaraan_id']==t['kendaraan_id']
 d['nama_sopir']='canonical-driver';md['nama_sopir']='canonical-driver'
 if plate!='W 123 UJ':d['nomor_polisi']=md['nomor_polisi']='canonical-plate';d['kendaraan_id']=md['kendaraan_id']='canonical-vehicle'
 d['audits']=[dict(aksi=a['aksi'],ringkasan=a['ringkasan'].replace(plate,'canonical-plate'),sesudah=json.loads(a['nilai_sesudah']))for a in raw['audits']];return d
async def rollback(id,f,k,p,answer):
 q=ROOT/'tools'/f'driver-replay-{C}.json';q.write_text(json.dumps(dict(id=id,path=F[f][0].path(k),payload=p,answer=answer)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/driver_identity_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(q),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release90-reader')});assert await child.wait()==0
 finally:q.unlink(missing_ok=True)
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await outside()
  async with Session()as db:seeded=list(await db.scalars(text('SELECT to_jsonb(s)::text FROM timbangan_sopir s WHERE id IN (910,911,912,913) ORDER BY id')))
  for f,k in [('incoming',k)for k in X.KINDS]+[('jasa',k)for k in J.KINDS]+[('bebas','BEBAS')]:
   for mode in ['new','alias']:
    p,q=await payload(c,f,k,mode),await payload(c,f,k,mode);before=await counts();os.environ[FLAG]='0';n=await post(c,f,k,p);os.environ[FLAG]='1';z=await post(c,f,k,q);assert n.status_code==z.status_code==200 and z.headers.get(F[f][1])=='laravel-rust',(f,k,mode,n.text,z.text)
    left,right=P.ident(n.json()),P.ident(z.json());names=[p['nama_sopir'],q['nama_sopir']]if mode=='new'else[PRIMARY,PRIMARY];assert await state(left,names[0])==await state(right,names[1]);after=await counts();assert after['drivers']==before['drivers']+(2 if mode=='new'else 0)and after['aliases']==before['aliases'];record('driver-first-native-rust-parity',family=f,kind=k,identity=mode,new_masters=2 if mode=='new'else 0)
    if k==('GABAH_KERING'if f!='bebas'else'BEBAS'):
     initial=(await V.raw(right))['ticket']
     for temporary in [True,False]:await N.second(c,left,temporary,True);await N.second(c,right,temporary);assert await state(left,names[0])==await state(right,names[1])
     raw=await V.raw(right);assert raw['ticket']['status_tiket']=='SELESAI'and len(raw['audits'])==3 and all(raw['ticket'][a]==initial[a]for a in ['nama_sopir','timbang1_kg','timbang1_waktu','kendaraan_id','aturan_snapshot']);await rollback(right,f,k,q,z.json());record('driver-whole-loop-replay-old90',family=f,identity=mode,one_ticket=True,audits=3)
    before=await counts();assert(await post(c,f,k,q)).json()==z.json()and await counts()==before
    assert(await post(c,f,k,{**q,'nama_sopir':'Sopir berbeda sintetis'})).status_code==409 and await counts()==before
  # Actual two actors, not merely a mismatched header: same canonical master, separate receipts.
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1))
   for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
    name=newname();p,q=await payload(c,f,k,nama_sopir=name),await payload(admin,f,k,nama_sopir=name.upper());before=await counts();zs=await asyncio.gather(post(c,f,k,p),post(admin,f,k,q,102));assert all(z.status_code==200 for z in zs),[(z.status_code,z.text)for z in zs];ids=[P.ident(z.json())for z in zs];assert ids[0]!=ids[1];after=await counts();assert after['drivers']==before['drivers']+1 and all(after[t]==before[t]+2 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman']);raw=[(await V.raw(i))['ticket']for i in ids];assert raw[0]['nama_sopir']==raw[1]['nama_sopir']and raw[0]['nama_sopir']in[name,name.upper()]
    assert(await post(c,f,k,p)).json()==zs[0].json()and(await post(admin,f,k,q,102)).json()==zs[1].json()and await counts()==after
    assert(await post(admin,f,k,p,102)).status_code==403 and await counts()==after;record('driver-two-actors-one-canonical-master-two-intents',family=f,cross_actor_original_key_http=403)
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   for mode in ['new','alias']:
    p=await payload(c,f,k,mode);before=await counts();zs=await asyncio.gather(*(post(c,f,k,p)for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs];after=await counts();assert after['drivers']==before['drivers']+(mode=='new')and all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman']);record('driver-same-intent-four-parallel',family=f,identity=mode)
    p=await payload(c,f,k,mode);old=rr._KLIEN.post;native=B.service._simpan_timbang_pertama_native
    async def forbidden(*a,**kw):raise AssertionError('No Native fallback after Rust dispatch')
    async def lost(*a,**kw):
     z=await old(*a,**kw)
     if a[0]==F[f][0].ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed driver ACK lost')
     return z
    rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbidden
    try:z=await post(c,f,k,p);assert z.status_code==503,z.text
    finally:rr._KLIEN.post=old
    after=await counts()
    try:z=await post(c,f,k,p);assert z.status_code==200 and await counts()==after
    finally:B.service._simpan_timbang_pertama_native=native
    record('driver-ACK-loss-replay-no-fallback',family=f,identity=mode)
  async with Session()as db:assert list(await db.scalars(text('SELECT to_jsonb(s)::text FROM timbangan_sopir s WHERE id IN (910,911,912,913) ORDER BY id')))==seeded
  assert await outside()==protected;record('all-unrelated-tables-including-aliases-stock-orders-receipts-unchanged',tables=len(protected))

async def gates():
 import base64,hmac
 from app.timbangan.barang_masuk.write import driver_identity as D
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   for mode in ['new','alias']:
    for gate in ['flag','capability','privilege','old90']:
     p=await payload(c,f,k,mode);caps=dict(rr._KEMAMPUAN);old=rr._KLIEN.post;calls=[];binary=os.environ['TERAFLOW_RUST_BIN'];privilege=D.PRIVILEGE
     if gate=='flag':os.environ[FLAG]='0'
     elif gate=='capability':rr._KEMAMPUAN.pop('first_driver_identity_v1',None)
     elif gate=='privilege':D.PRIVILEGE='SELECT false'
     else:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release90-reader');await rr.mulai();old=rr._KLIEN.post
     async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
     rr._KLIEN.post=spy
     assert await D.database_ready()is False
     try:z=await post(c,f,k,p);assert z.status_code==200 and not calls and z.headers.get(F[f][1])is None,z.text
     finally:
      rr._KLIEN.post=old;os.environ[FLAG]='1';rr._KEMAMPUAN=caps;D.PRIVILEGE=privilege
      if gate=='old90':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
     record('driver-before-dispatch-native-gate',family=f,identity=mode,condition=gate)
    p=await payload(c,f,k,mode);before=await counts();numbers=await P.numbers();await rr.tutup();os.environ[FLAG]='0';await rr.mulai();os.environ[FLAG]='1'
    try:z=await post(c,f,k,p);assert z.status_code==409 and await counts()==before and await P.numbers()==numbers,z.text
    finally:await rr.tutup();await rr.mulai()
    z=await post(c,f,k,p);assert z.status_code==200;before=await counts();os.environ[FLAG]='0'
    try:retry=await post(c,f,k,p);assert retry.json()==z.json()and retry.status_code==200 and await counts()==before
    finally:os.environ[FLAG]='1'
    record('driver-backend-flag-off-atomic-reject-and-receipt-replay',family=f,identity=mode)
   for value in ['LAIN-LAIN','—','unknown','123','x'*101]:
    p=await payload(c,f,k,nama_sopir=value);before=await counts();numbers=await P.numbers();z=await post(c,f,k,p);assert z.status_code==422 and await counts()==before and await P.numbers()==numbers,z.text;record('invalid-driver-no-master-number-ticket',family=f,input=value[:20])
   for condition in ['foreign-company','access','driver-stale','alias-retarget','alias-delete','alias-added']:
    mode='alias'if condition.startswith('alias-')and condition!='alias-added'else'new'if condition=='alias-added'else'stored'if condition=='driver-stale'else'new'
    p=await payload(c,f,k,'alias'if mode=='alias'else'new',**({'nama_sopir':'sopir sintetis'}if mode=='stored'else{}));old=rr._KLIEN.post;before=await counts();numbers=await P.numbers();observed=[]
    from app.timbangan.sopir import normalisasi_nama
    inputkey=normalisasi_nama(p['nama_sopir'])[1]
    async def stale(*a,**kw):
     if a[0]==F[f][0].ENDPOINT:
      if condition=='foreign-company':
       h=dict(kw['headers']);raw=h['x-riwayat-proof'];claims=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claims['company_id']=83-C;raw=base64.urlsafe_b64encode(json.dumps(claims,separators=(',',':')).encode()).decode().rstrip('=');h['x-riwayat-proof']=raw;h['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=h
      else:
       sql={'access':f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",'driver-stale':"UPDATE timbangan_sopir SET nama='Sopir berubah' WHERE id=910",'alias-retarget':"UPDATE timbangan_sopir_alias SET sopir_id=913 WHERE kunci_nama=:key",'alias-delete':"DELETE FROM timbangan_sopir_alias WHERE kunci_nama=:key",'alias-added':"INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) VALUES(:key,'Alias baru sintetis',911)"}[condition]
       async with Session()as db:await db.execute(text(sql),{'key':inputkey});await db.commit()
      observed.append(await counts())
     return await old(*a,**kw)
    rr._KLIEN.post=stale
    try:z=await post(c,f,k,p);assert z.status_code==(403 if condition in ['foreign-company','access']else 409)and observed and await counts()==observed[0]and await P.numbers()==numbers,(condition,z.status_code,z.text)
    finally:
     rr._KLIEN.post=old
     async with Session()as db:
      await db.execute(text(f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'"));await db.execute(text("UPDATE timbangan_sopir SET nama='Sopir sintetis' WHERE id=910"));await db.execute(text('DELETE FROM timbangan_sopir_alias WHERE kunci_nama=:key'),{'key':inputkey})if condition.startswith('alias-')else None
      if condition in ['alias-retarget','alias-delete']:await db.execute(text('INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) VALUES(:key,:name,911)'),{'key':inputkey,'name':ALIAS})
      await db.commit()
    assert(await post(c,f,k,p)).status_code==200;record('driver-snapshot-authority-reject-no-partial-write',family=f,condition=condition)
  # A legitimate concurrent Native registrar chooses the spelling for this normalized key.
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   p=await payload(c,f,k,nomor_polisi=N.plate());old=rr._KLIEN.post;winner=p['nama_sopir'].upper();ran=False
   async def register(*a,**kw):
    nonlocal ran
    if a[0]==F[f][0].ENDPOINT and not ran:
     ran=True
     from app.timbangan.sopir import nama_utama
     async with Session()as db:assert await nama_utama(db,winner)==winner;await db.commit()
    return await old(*a,**kw)
   rr._KLIEN.post=register
   try:z=await post(c,f,k,p);assert z.status_code==200,z.text
   finally:rr._KLIEN.post=old
   await state(P.ident(z.json()),winner,p['nomor_polisi']);record('concurrent-Native-driver-winner-spelling-projected-to-ticket-process',family=f,new_vehicle=True)
  # Fail after both master writes: no driver, vehicle, number, ticket or receipt survives.
  for table in ['timbangan_muatan','timbangan_audit']:
   f,k='incoming','GABAH_KERING';p=await payload(c,f,k,nomor_polisi=N.plate());before=await counts();numbers=await P.numbers()
   async with Session()as db:await db.execute(text("CREATE FUNCTION fixture_driver_fail() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'synthetic rollback'; END$$"));await db.execute(text(f'CREATE TRIGGER fixture_driver_fail BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION fixture_driver_fail()'));await db.commit()
   try:z=await post(c,f,k,p);assert z.status_code==503 and await counts()==before and await P.numbers()==numbers,z.text
   finally:
    async with Session()as db:await db.execute(text(f'DROP TRIGGER fixture_driver_fail ON {table}'));await db.execute(text('DROP FUNCTION fixture_driver_fail()'));await db.commit()
   assert(await post(c,f,k,p)).status_code==200;record('driver-vehicle-number-ticket-audit-receipt-atomic-rollback',fault=table)
  # Unicode casefold follows the exact Native helper; similar names stay separate.
  for names in [('Ｓｏｐｉｒ Straße sintetis','SOPIR STRASSE SINTETIS'),('Sopir Ari sintetis','Sopir Arif sintetis')]:
   before=await counts();ids=[]
   for name in names:
    p=await payload(c,'incoming','GABAH_KERING',nama_sopir=name);z=await post(c,'incoming','GABAH_KERING',p);assert z.status_code==200,z.text;ids.append(P.ident(z.json()))
   raw=[(await V.raw(i))['ticket']for i in ids];same=names[0].startswith('Ｓ');assert(raw[0]['nama_sopir']==raw[1]['nama_sopir'])is same and(await counts())['drivers']==before['drivers']+(1 if same else 2);record('unicode-normalization-or-similar-name-not-fuzzy-merge',same_normalized_key=same,two_tickets=True)
  # Spoofed selection IDs cannot change the server's confirmed target or write an alias.
  p=await payload(c,'incoming','GABAH_KERING','alias',sopir_id='913',alias_sopir_id='913');before=await counts();z=await post(c,'incoming','GABAH_KERING',p);assert z.status_code==200 and(await V.raw(P.ident(z.json())))['ticket']['nama_sopir']==PRIMARY and(await counts())['aliases']==before['aliases'];record('client-cannot-retarget-or-create-confirmed-alias')


async def prepare_ui(page,origin,f,k,mode,identity):
 module=F[f][0];key=await module.prepare(page,origin,k,mode,*([]if f=='incoming'else[1]));raw=ALIAS if identity=='alias'else newname();await page.locator('[name="nama_sopir"]').fill(raw);return key,raw,PRIMARY if identity=='alias'else raw
async def finish_ui(page,origin,id,f,mode,expected,expected_plate='W 123 UJ'):
 original=N.normalized
 async def verify(id,plate):return await state(id,expected,plate)
 N.normalized=verify
 try:await N.finish_ui(page,origin,id,f,mode,expected_plate)
 finally:N.normalized=original
 assert(await V.raw(id))['ticket']['nama_sopir']==expected
async def browser():
 from playwright.async_api import async_playwright
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    index=0
    for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
     for identity in ['new','alias']:
      for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
       index+=1
       if index<=int(os.getenv('UI_SKIP','0')):continue
       N.ui_flags(mode);ctx=await J.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)));label=f+'-'+identity+'-'+mode+'-'+str(width)
       try:
        key,raw,expected=await prepare_ui(page,origin,f,k,mode,identity);before=await counts();await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True)
        async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+F[f][0].path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
        z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get(F[f][1])=='laravel-rust';id=P.ident(answer);after=await counts();assert after['drivers']==before['drivers']+(identity=='new')and after['aliases']==before['aliases'];assert(await V.raw(id))['ticket']['nama_sopir']==expected;await finish_ui(page,origin,id,f,mode,expected);await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True);assert not errors,errors;record('driver-operator-first-active-draft-finish-detail-history',family=f,identity=identity,mode=mode,width=width,one_ticket=True,audits=3)
       except Exception:
        await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
       finally:await ctx.close()
    for mode,width in [('native',390),('react',1280)]:
     N.ui_flags(mode);ctx=await J.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
     try:
      f,k='incoming','GABAH_KERING';key,raw,expected=await prepare_ui(page,origin,f,k,mode,'new');plate=N.plate();await page.locator('[name="nomor_polisi"]').fill(plate);before=await counts()
      async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+X.path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
      z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get(F[f][1])=='laravel-rust';after=await counts();assert all(after[t]==before[t]+1 for t in ['drivers','vehicles','timbangan_transaksi','timbangan_audit','timbangan_kiriman']);await finish_ui(page,origin,P.ident(answer),f,mode,expected,plate);await page.screenshot(path=str(OUT/f'joint-driver-vehicle-{mode}-{width}.png'),full_page=True);record('joint-new-driver-and-vehicle-full-operator-loop',mode=mode,width=width,one_master_each=True,one_ticket=True,audits=3)
     finally:await ctx.close()
   finally:await b.close()
async def recovery():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def build():return {'commit':'driver-candidate-private'}
 B.app.add_api_route('/__fixture_build',build)
 index=0
 for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
  for identity,mode,width in [('new','native',390),('alias','react',1280)]:
   index+=1
   if index<=int(os.getenv('RECOVERY_SKIP','0')):continue
   N.ui_flags(mode);sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;label=f+'-'+identity+'-'+mode;log=(OUT/(label+'-old90.log')).open('w')
   try:
    old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/driver_identity_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release90-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
    async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
     for _ in range(200):
      try:
       z=await probe.get('/__fixture_build')
       if z.status_code==200:assert z.json()['commit']=='e184f5855a7dac2362fe433db86488b4a7c6a26c';break
      except httpx.HTTPError:pass
      assert old.returncode is None;await asyncio.sleep(.05)
     else:raise AssertionError('exact90 fixture server did not start')
    async with async_playwright()as pw:
     b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await J.context(b,origin,width);page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
     try:
      key,raw,expected=await prepare_ui(page,origin,f,k,mode,identity);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type="submit"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert(await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await counts()==before
      old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
      while not server.started:await asyncio.sleep(.02)
      async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+F[f][0].path(k))as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
      z=await pending.value;answer=await E.saved_answer(key);assert z.status==200 and z.headers.get(F[f][1])=='laravel-rust';await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc;after=await counts();assert after['drivers']==before['drivers']+(identity=='new')and all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman']);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),f,mode,expected);await page.screenshot(path=str(OUT/(label+'-cutover90.png')),full_page=True);record('driver-exact90-old-queue-same-tab-cutover-full-loop',family=f,identity=identity,mode=mode,width=width,same_document_origin_key=True)
     finally:await ctx.close();await b.close()
   finally:
    if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
    if server:server.should_exit=True
    if task:await task
    log.close();sock.close()
 # Reuse the unchanged queue UI; both server resolution modes are covered by API ACK tests.
 N.ui_flags('react')
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   b=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await J.context(b,origin,390);page=await ctx.new_page();page.on('dialog',lambda d:d.accept());old=rr._KLIEN.post;f,k='incoming','GABAH_KERING'
   try:
    key,raw,expected=await prepare_ui(page,origin,f,k,'react','new');before=await counts()
    async def lost(*a,**kw):
     z=await old(*a,**kw)
     if a[0]==X.ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic driver ACK lost')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+X.path(k))as pending:await page.locator('form[data-simpan-luring] button[type="submit"]').click()
    assert(await pending.value).status==503;rr._KLIEN.post=old;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();after=await counts();assert all(after[t]==before[t]+1 for t in ['drivers','timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
    async with page.expect_response(lambda q:q.request.method=='POST'and q.url==origin+X.path(k))as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    assert(await pending.value).status==200 and await counts()==after;answer=await E.saved_answer(key);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await finish_ui(page,origin,P.ident(answer),f,'react',expected);await page.screenshot(path=str(OUT/'driver-mobile-ACK-recovered.png'),full_page=True);record('driver-mobile-ACK-retry-full-loop',width=390,one_ticket_audit_per_intent=True)
   finally:rr._KLIEN.post=old;await ctx.close();await b.close()


async def edges():
 import importlib
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1))
   for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
    p=await payload(c,f,k);before=await counts();zs=await asyncio.gather(post(c,f,k,p),post(admin,f,k,p,102));assert sorted(z.status_code for z in zs)==[200,403],[(z.status_code,z.text)for z in zs];after=await counts();assert all(after[t]==before[t]+1 for t in ['drivers','timbangan_transaksi','timbangan_audit','timbangan_kiriman']);record('same-key-two-actors-race-one-owner-one-master-ticket',family=f)
  for f,k in [('incoming','GABAH_KERING'),('jasa','GABAH_KERING'),('bebas','BEBAS')]:
   for mode in ['new','alias']:
    p=await payload(c,f,k,mode);before=await counts();old=rr._KLIEN.post;ran=False
    async def native_wins(*a,**kw):
     nonlocal ran
     if a[0]==F[f][0].ENDPOINT and not ran:
      ran=True;os.environ[FLAG]='0'
      try:w=await post(c,f,k,p);assert w.status_code==200,w.text
      finally:os.environ[FLAG]='1'
      plan=json.loads(kw['json']['payload']);proof=importlib.import_module({'incoming':'app.timbangan.barang_masuk.write.first','jasa':'app.timbangan.jasa_masuk.write.first','bebas':'app.timbangan.jasa_timbang.write.first_two'}[f]).proof;kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
     return await old(*a,**kw)
    rr._KLIEN.post=native_wins
    try:z=await post(c,f,k,p);assert z.status_code==200,z.text
    finally:rr._KLIEN.post=old
    after=await counts();assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])and after['drivers']==before['drivers']+(mode=='new');record('driver-Native-winner-after-Rust-preflight-one-receipt',family=f,identity=mode)
   # Snapshot belongs to this journey; later confirmed-alias changes apply to a new intent.
   p=await payload(c,f,k,'alias');z=await post(c,f,k,p);assert z.status_code==200;id=P.ident(z.json());initial=(await V.raw(id))['ticket']
   async with Session()as db:await db.execute(text('UPDATE timbangan_sopir_alias SET sopir_id=913 WHERE kunci_nama=:k'),{'k':ALIAS.casefold()});await db.commit()
   try:
    for temporary in [True,False]:await N.second(c,id,temporary)
    raw=await V.raw(id);assert raw['ticket']['nama_sopir']==PRIMARY and raw['ticket']['timbang1_kg']==initial['timbang1_kg']and raw['ticket']['status_tiket']=='SELESAI'and len(raw['audits'])==3
    before=await counts();assert(await post(c,f,k,p)).json()==z.json()and await counts()==before
    q=await payload(c,f,k,'alias');w=await post(c,f,k,q);assert w.status_code==200 and P.ident(w.json())!=id and(await V.raw(P.ident(w.json())))['ticket']['nama_sopir']=='Sopir Lain sintetis';record('later-confirmed-alias-change-does-not-rewrite-prior-journey',family=f,old_reading_and_name_invariant=True,new_intent_uses_new_confirmed_target=True)
   finally:
    async with Session()as db:await db.execute(text('UPDATE timbangan_sopir_alias SET sopir_id=911 WHERE kunci_nama=:k'),{'k':ALIAS.casefold()});await db.commit()
  # No-queue and excluded external branches retain the exact existing Native entry point.
  for label,f,k in [('no-queue','incoming','GABAH_KERING'),('no-queue','jasa','GABAH_KERING'),('no-queue','bebas','BEBAS'),('external','incoming','MENIR_MASUK')]:
   p=await payload(c,f,k);old=rr._KLIEN.post;calls=[]
   async def spy(*a,**kw):calls.append(a[0]);return await old(*a,**kw)
   rr._KLIEN.post=spy
   try:z=await c.post(F[f][0].path(k),data=p)if label=='no-queue'else await post(c,f,k,p);assert z.status_code==(303 if label=='no-queue'else 200)and not calls,(label,z.status_code,z.text)
   finally:rr._KLIEN.post=old
   record('excluded-driver-branch-remains-Native',family=f,branch=label)
  # Stored first modes share this DAO but do not acquire the new alias-resolution path.
  from transfer_entry import payload as tp,post as ts
  from hmu_core import Warehouse,PenempatanGudang
  async with Session()as db:db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang tujuan sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
  for family in ['incoming','external','jasa','bebas','transfer']:
   if family=='transfer':a,b=await tp(c),await tp(c);flag='TERAFLOW_RUST_TRANSFER_SIMPAN';send=lambda p:ts(c,p)
   else:
    kind='BEBAS'if family=='bebas'else'MENIR_MASUK'if family=='external'else'GABAH_KERING';mod=X if family=='external'else F[family][0];a,b=await mod.payload(c,kind),await mod.payload(c,kind);flag={'incoming':'TERAFLOW_RUST_TIMBANG_PERTAMA_MASUK','external':'TERAFLOW_RUST_TIMBANG_PERTAMA_HASIL_SAMPING','jasa':'TERAFLOW_RUST_TIMBANG_PERTAMA_JASA','bebas':'TERAFLOW_RUST_BEBAS_DUA_PERTAMA'}[family];send=lambda p:mod.post(c,kind,p)
   os.environ[flag]='0';n=await send(a);os.environ[flag]='1';z=await send(b);assert n.status_code==z.status_code==200,(family,n.text,z.text);left,right=await A.state(P.ident(n.json())),await A.state(P.ident(z.json()));left['lintasan_transfer']=(await V.raw(P.ident(n.json())))['ticket']['lintasan_transfer'];right['lintasan_transfer']=(await V.raw(P.ident(z.json())))['ticket']['lintasan_transfer'];assert left==right,(family,left,right);record('known-driver-shared-DAO-native-rust-regression',family=family)
async def alias_lock():
 from app.timbangan.sopir import normalisasi_nama
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);p=await payload(c,'incoming','GABAH_KERING');key=normalisasi_nama(p['nama_sopir'])[1];gate=99100+C;server=None;alias=None
  async with Session()as db:await db.execute(text(f"CREATE FUNCTION fixture_driver_wait() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN PERFORM pg_advisory_xact_lock({gate});RETURN NEW;END$$"));await db.execute(text('CREATE TRIGGER fixture_driver_wait BEFORE INSERT ON timbangan_sopir FOR EACH ROW EXECUTE FUNCTION fixture_driver_wait()'));await db.commit()
  async with B.engine.connect()as owner:
   await owner.execute(text('SELECT pg_advisory_lock(:g)'),{'g':gate})
   try:
    server=asyncio.create_task(post(c,'incoming','GABAH_KERING',p))
    for _ in range(40):
     async with Session()as db:waiting=await db.scalar(text("SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND objid=:g AND NOT granted"),{'g':gate})
     if waiting:break
     await asyncio.sleep(.01)
    else:raise AssertionError('Driver insert did not reach owned synthetic gate')
    async def confirm():
     async with Session()as db:await db.execute(text('INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id) VALUES(:k,:n,911)'),{'k':key,'n':p['nama_sopir']});await db.commit()
    alias=asyncio.create_task(confirm())
    for _ in range(40):
     async with Session()as db:blocked=await db.scalar(text("SELECT count(*) FROM pg_locks WHERE relation='timbangan_sopir_alias'::regclass AND mode='RowExclusiveLock' AND NOT granted"))
     if blocked:break
     await asyncio.sleep(.01)
    else:raise AssertionError('Concurrent alias mutation was not held outside the first-weigh unit')
    assert not alias.done();await owner.execute(text('SELECT pg_advisory_unlock(:g)'),{'g':gate});z=await server;assert z.status_code==200,z.text;await alias;id=P.ident(z.json());raw=await V.raw(id);assert raw['ticket']['nama_sopir']==p['nama_sopir'];before=await counts();assert(await post(c,'incoming','GABAH_KERING',p)).json()==z.json()and await counts()==before;record('alias-mutation-serialized-after-first-weigh-commit',same_journey_name_invariant=True,confirmed_alias_not_written_by_Rust=True)
   finally:
    await owner.execute(text('SELECT pg_advisory_unlock(:g)'),{'g':gate})
    for t in [server,alias]:
     if t and not t.done():t.cancel()
    await asyncio.gather(*(t for t in [server,alias]if t),return_exceptions=True)
    async with Session()as db:await db.execute(text('DROP TRIGGER fixture_driver_wait ON timbangan_sopir'));await db.execute(text('DROP FUNCTION fixture_driver_wait()'));await db.commit()


async def health_gate():
 from starlette.responses import Response
 from app.timbangan.main import health
 from app.timbangan.barang_masuk.write import driver_identity as D
 original=D.PRIVILEGE;caps=dict(rr._KEMAMPUAN)
 for gate in ['ready','flag','privilege','capability']:
  if gate=='flag':os.environ[FLAG]='0'
  elif gate=='privilege':D.PRIVILEGE='SELECT false'
  elif gate=='capability':rr._KEMAMPUAN.pop('first_driver_identity_v1',None)
  try:
   response=Response();data=await health(response);assert data['status']=='ok'and data['skema']['selaras'];expected='laravel-rust-ready'if gate=='ready'else'native';assert response.headers['x-teraflow-driver-identity-writer']==expected;record('driver-health-existing-database-privilege-gate',condition=gate,header=expected)
  finally:os.environ[FLAG]='1';D.PRIVILEGE=original;rr._KEMAMPUAN=dict(caps)

async def main():
 from app.timbangan import klien_produksi
 original_pf=klien_produksi._minta;writes=[];reads=[]
 async def boundary(*a,**kw):
  if a[0]=='GET':assert not klien_produksi.terkonfigurasi();reads.append(a[1]);return await original_pf(*a,**kw)
  writes.append(a[0]);raise AssertionError('No PadiFlow writes in independent driver flow')
 klien_produksi._minta=boundary
 try:
  await seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_driver_identity_v1')is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='transactions':await transactions()
  elif phase=='edges':await edges()
  elif phase=='lock':await alias_lock()
  elif phase=='health':await health_gate()
  elif phase=='gates':await gates()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:raise AssertionError('Unknown targeted phase')
  assert not writes;record('no-padiflow-write',count=0,unconfigured_read_attempts=len(reads))
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()),indent=2))
 finally:klien_produksi._minta=original_pf;await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
