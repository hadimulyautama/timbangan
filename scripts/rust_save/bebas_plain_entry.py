"""Synthetic-only BEBAS HTML receipt and Rust delta."""
import os,sys,asyncio,json,hashlib
from pathlib import Path
from urllib.parse import urlsplit
u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_save_')
import httpx
from sqlalchemy import text
import driver_identity_entry as D
import once_identity_entry as O
import native_plain_entry as V
B,A,P,ROOT,OUT,C,rr=D.B,D.A,D.P,D.ROOT,D.OUT,D.C,D.rr
from app.timbangan.barang_masuk.write import native_plain as N
FLAG='TERAFLOW_RUST_PLAIN_BEBAS';NF='TERAFLOW_NATIVE_PLAIN_BEBAS_RECEIPT';PATH='/timbangan/timbang/BEBAS';results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,production=False),indent=2))
async def payload(c,mode='DUA_KALI',driver='stored',vehicle='stored',**kw):
 return await O.payload(c,driver=driver,vehicle=vehicle,cara_timbang=mode,waktu=V.F.STAMP,berat_kg='15000'if mode=='DUA_KALI'else'5000',**kw)
async def second(c,id,action='sementara',**kw):return await V.second_payload(c,id,aksi=action,nomor_acuan='',berat_acuan_kg='0',waktu=V.F.STAMP,**kw)

async def post(c,p,id=None):return await c.post(PATH if id is None else f'/timbangan/tiket/{id}',data=p)
async def receipt(key):
 async with B.Session()as db:
  r=await db.get(B.TimbanganKiriman,key);return json.loads(r.jawaban)if r is not None and r.jawaban else None
async def saved(c,p,id=None,native=False):
 prior=os.getenv(FLAG,'1');os.environ[FLAG]='0'if native else prior
 try:z=await post(c,p,id)
 finally:os.environ[FLAG]=prior

 i=V.ident(z);assert(z.headers.get('x-teraflow-plain-bebas-writer')=='laravel-rust')!=native,(native,dict(z.headers))
 return i,z
async def new(c,mode='DUA_KALI',**kw):
 p=await payload(c,mode,**kw);i,z=await saved(c,p);return i,p,z
async def normalized(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None);raw=await D.V.raw(id);t=raw['ticket'];md=d['process']['metadata_domain']
 assert t['arah']==t['jenis_kode']=='BEBAS'and t['supplier_id']is None and t['pelanggan_id']in(1,2)and not t['jasa']
 assert d['process']['jenis_pemilik']=='pabrik'and d['process']['id_pemilik']is None
 for obj in (d,md):
  for k in ('nama_sopir','nomor_polisi','kendaraan_id'):
   if k in obj:obj[k]='canonical-'+k if obj[k]is not None else None
 d['audits']=[dict(aksi=a['aksi'],sesudah=json.loads(a['nilai_sesudah']))for a in raw['audits']]
 return d
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);protected=await D.outside()
  for mode in ('SEKALI','DUA_KALI'):
   for driver,vehicle in [('stored','stored'),('new','new'),('alias','new'),('stored','none')]:
    ps=[await payload(c,mode,driver,vehicle)for _ in range(2)];ids=[]
    for n,p in enumerate(ps):
     id,z=await saved(c,p,native=n==0);ids.append(id)
     assert(await B.snapshot(id))['status_tiket']==('SELESAI'if mode=='SEKALI'else'TERBUKA')
     if mode=='DUA_KALI':
      first=(await D.V.raw(id))['ticket']
      for action in ('sementara','selesai'):await saved(c,await second(c,id,action),id,native=n==0)
      final=(await D.V.raw(id))['ticket'];assert all(final[k]==first[k]for k in ('timbang1_kg','timbang1_waktu','tara_lain_kg','nama_sopir','nomor_polisi'))
    assert await normalized(ids[0])==await normalized(ids[1]),(mode,driver,await normalized(ids[0]),await normalized(ids[1]))
    for id,p in zip(ids,ps):
     s=await B.snapshot(id);assert s['audits'].count('SIMPAN_TIMBANG_1')==1 and s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==(mode=='DUA_KALI')
     before=await D.counts();assert V.ident(await post(c,p))==id and await D.counts()==before
    record('native-rust-whole-loop',mode=mode,driver=driver,vehicle=vehicle)
  assert await D.outside()==protected;record('PF-stock-order-receipt-invariant',tables=len(protected))
  for mode in ('SEKALI','DUA_KALI'):
   p,q=await payload(c,mode),await payload(c,mode);before=await D.counts()
   zs=await asyncio.gather(*(post(c,p)for _ in range(4)));id=V.ident(zs[0]);assert len({V.ident(z)for z in zs})==1
   after=await D.counts();assert all(after[t]==before[t]+1 for t in ('timbangan_transaksi','timbangan_audit','timbangan_kiriman'))
   assert(await post(c,{**p,'berat_kg':'4001'})).status_code==409 and await D.counts()==after
   other=V.ident(await post(c,q));assert other!=id
   before=await D.counts()
   for body,i in ((p,id),(q,other)):assert V.ident(await post(c,body))==i
   assert await D.counts()==before
   if mode=='DUA_KALI':
    body=await second(c,id);zs=await asyncio.gather(*(post(c,body,id)for _ in range(4)));assert all(V.ident(z)==id for z in zs)
    assert(await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==1
    for _ in range(2):await saved(c,await second(c,id),id)
    assert(await B.snapshot(id))['audits'].count('SIMPAN_SEMENTARA')==3
   record('four-retries-two-independent-intents',mode=mode)
  for stage in ('SEKALI','DUA_KALI','draft','final'):
   id=None if stage in ('SEKALI','DUA_KALI')else(await new(c))[0];body=await payload(c,stage)if id is None else await second(c,id,'sementara'if stage=='draft'else'selesai')
   old=rr._KLIEN.post;one=B.service._simpan_timbang_pertama_native;two=B.service._simpan_timbang_kedua_native
   async def forbid(*a,**kw):raise AssertionError('No Native after Rust dispatch')
   async def lost(*a,**kw):
    z=await old(*a,**kw);assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK lost')
   rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbid;B.service._simpan_timbang_kedua_native=forbid
   try:z=await post(c,body,id);assert z.status_code==503 and body['kunci']in z.text and 'Coba lagi kiriman yang sama'in z.text
   finally:rr._KLIEN.post=old;B.service._simpan_timbang_pertama_native=one;B.service._simpan_timbang_kedua_native=two
   before=await D.counts();i=V.ident(await post(c,body,id));assert await D.counts()==before
   os.environ[FLAG]='0';await rr.tutup()
   try:assert V.ident(await post(c,body,id))==i and await D.counts()==before
   finally:os.environ[FLAG]='1';await rr.mulai()
   record('committed-ACK-lost-rust-and-native-replay',stage=stage)
  await rr.tutup()
  try:
   for mode in ('SEKALI','DUA_KALI'):
    p=await payload(c,mode);id,z=await saved(c,p,native=True)
    if mode=='DUA_KALI':
     for action in ('sementara','selesai'):await saved(c,await second(c,id,action),id,native=True)
    assert(await B.snapshot(id))['status_tiket']=='SELESAI';record('native-floor-sidecar-down-whole-loop',mode=mode)
  finally:await rr.mulai()
  for stage in ('SEKALI','DUA_KALI','draft','final'):
   id=None if stage in ('SEKALI','DUA_KALI')else(await new(c))[0];p=await payload(c,stage,driver='new',vehicle='new')if id is None else await second(c,id,'sementara'if stage=='draft'else'selesai')
   before=await D.counts();nums=await P.numbers();s=await B.snapshot(id)if id else None
   async with B.Session()as db:
    await db.execute(text("CREATE FUNCTION fixture_bebas_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END $$"));await db.execute(text('CREATE TRIGGER fixture_bebas_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_bebas_fail()'));await db.commit()
   try:
    z=await post(c,p,id);assert z.status_code==503 and await D.counts()==before and await P.numbers()==nums and await receipt(p['kunci'])is None
    if id:assert await B.snapshot(id)==s
   finally:
    async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_bebas_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_bebas_fail()'));await db.commit()
   await saved(c,p,id);record('atomic-identity-number-ticket-audit-receipt-rollback',stage=stage)

async def old_plain(p,id=None):
 f=ROOT/'tools'/f'bebas100-{C}.json';f.write_text(json.dumps(dict(payload=p,id=id)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_plain_legacy.py'),env={**os.environ,'LEGACY_PAYLOAD':str(f)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
  data,_=await child.communicate();assert child.returncode==0,data.decode();return json.loads(data.decode().split('RESULT=')[-1])
 finally:f.unlink(missing_ok=True)
async def body_for(c,stage):
 if stage in ('SEKALI','DUA_KALI'):return None,await payload(c,stage)
 id,_,_=await new(c);return id,await second(c,id,'sementara'if stage=='draft'else'selesai')
async def gates():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for stage in ('SEKALI','DUA_KALI','draft','final'):
   for gate in ('flag','capability','old-binary'):
    id,p=await body_for(c,stage);caps=dict(rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN']
    if gate=='flag':os.environ[FLAG]='0'
    elif gate=='capability':rr._KEMAMPUAN.pop('first_bebas_plain_once_v1'if stage=='SEKALI'else'first_bebas_plain_two_v1'if stage=='DUA_KALI'else'second_bebas_plain_v1')
    else:await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release100-reader');await rr.mulai()
    old=rr._KLIEN.post
    async def forbid(*a,**kw):raise AssertionError('Fallback must happen before RPC')
    rr._KLIEN.post=forbid
    try:
     z=await post(c,p,id);V.ident(z);assert z.headers.get("x-teraflow-plain-bebas-writer")is None and z.headers.get("x-teraflow-native-plain-receipt")=="v1"
    finally:
     rr._KLIEN.post=old;os.environ[FLAG]='1'
     if gate=='old-binary':await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await rr.mulai()
     else:rr._KEMAMPUAN=caps
    record('pre-dispatch-native-floor',stage=stage,gate=gate)
  # Backend flags remain authoritative for already prepared requests.
  for flag in (FLAG,NF):
   jobs=[(stage,*await body_for(c,stage))for stage in ('SEKALI','DUA_KALI','draft','final')]
   await rr.tutup();os.environ[flag]='0';await rr.mulai();os.environ[flag]='1'
   try:
    for stage,id,p in jobs:
     before=await D.counts();z=await post(c,p,id);assert z.status_code==409 and await D.counts()==before and await receipt(p['kunci'])is None
     record('backend-flag-rejects-prepared-request',stage=stage,flag=flag)
   finally:await rr.tutup();os.environ[flag]='1';await rr.mulai()
  # Pending receipt inserted between gateway read and Rust cannot be adopted.
  for stage in ('SEKALI','DUA_KALI','draft','final'):
   id,p=await body_for(c,stage);old=rr._KLIEN.post;baseline={}
   async def pending(*a,**kw):
    plan=json.loads(kw['json']['payload'])
    async with B.Session()as db:db.add(B.TimbanganKiriman(kunci=plan['key'],akun_id=101,jalur=plan['path'],sidik=plan['fingerprint']));await db.commit()
    baseline.update(await D.counts());return await old(*a,**kw)
   rr._KLIEN.post=pending
   try:z=await post(c,p,id);assert z.status_code==503 and await D.counts()==baseline and await receipt(p['kunci'])is None
   finally:rr._KLIEN.post=old
   record('pending-after-preflight-no-adoption',stage=stage)
  # Actual old100 first writes are canonical by key; old draft ACK is unknown.
  for mode in ('SEKALI','DUA_KALI'):
   p=await payload(c,mode);old=await old_plain(p);id=old['id'];assert old['receipt']is None
   before=await D.counts();assert V.ident(await post(c,p))==id and(await D.counts())['timbangan_audit']==before['timbangan_audit']
   if mode=='DUA_KALI':
    body=await second(c,id);body.pop('native_receipt_proof');old=await old_plain(body,id);assert old['receipt']is None
    before=await D.counts();z=await post(c,body,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'not in z.text and await D.counts()==before
    fresh=await second(c,id,'selesai');await saved(c,fresh,id)
   record('exact100-first-key-and-unproven-draft-ACK',mode=mode)
  id,_,_=await new(c);p=await second(c,id);p.pop('native_receipt_proof');await saved(c,p,id);before=await D.counts()
  assert V.ident(await post(c,p,id))==id and await D.counts()==before;record('old-tab-uncommitted-first-draft-key-unchanged')
  # Snapshot version, actor and tenant are not guessed from weight/name.
  id,first,raw=await new(c);p,q=await second(c,id),await second(c,id)
  await saved(c,p,id);before=await D.counts();assert(await post(c,q,id)).status_code==409 and await D.counts()==before
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
   admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));assert(await post(admin,first)).status_code==403
   body=await second(admin,id,'selesai');await saved(admin,body,id)
  async with B.Session()as db:
   t=await db.get(B.TimbanganTransaksi,id);r=await db.get(B.TimbanganKiriman,body['kunci']);assert t.timbang1_petugas_id==101 and t.timbang2_petugas_id==102 and r.akun_id==102
  record('stale-form-and-two-real-actors',stale_http=409,owner_http=403)
  for mode in ('SEKALI','DUA_KALI'):
   for key in ('','legacy-'+os.urandom(8).hex()):
    p=await payload(c,mode);p['kunci']=key;z=await post(c,p);V.ident(z);assert z.headers.get('x-teraflow-plain-bebas-writer')is None and await receipt(key)is None
   record('legacy-no-UUID-remains-native',mode=mode)
  # Existing queue contract stays JSON; same payload/capture may replay in HTML.
  for mode in ('SEKALI','DUA_KALI'):
   p=await payload(c,mode,driver='alias',vehicle='new');z=await c.post(PATH,data=p,headers=A.headers(p));assert z.status_code==200 and z.headers.get('x-teraflow-plain-bebas-writer')is None
   id=P.ident(z.json());before=await D.counts();assert V.ident(await post(c,p))==id and await D.counts()==before
   if mode=='DUA_KALI':
    body=await second(c,id);z=await B.post(c,id,body);assert z.status_code==200
    before=await D.counts();assert V.ident(await post(c,body,id))==id and await D.counts()==before
   record('queued-JSON-and-identical-capture-HTML-replay',mode=mode)
  # Native replay-only gate preserves committed receipt; fresh action held.
  id,p,_=await new(c);before=await D.counts();os.environ[NF]='0'
  try:
   assert V.ident(await post(c,p))==id and await D.counts()==before
   fresh=await second(c,id);z=await post(c,fresh,id);assert z.status_code==503 and await D.counts()==before
  finally:os.environ[NF]='1'
  record('native-replay-only-new-intent-held')
  # HTTP health readiness actual function, no startup workers.
  from starlette.responses import Response
  from app.timbangan.main import health
  for flag in ('ready',FLAG,NF):
   if flag!='ready':os.environ[flag]='0'
   try:
    r=Response();h=await health(r);assert h['status']=='ok'and h['skema']['selaras']
    assert r.headers['x-teraflow-plain-bebas-writer']==('laravel-rust-ready'if flag=='ready'else'native')
   finally:
    if flag!='ready':os.environ[flag]='1'
  record('health-gated-plain-bebas-readiness')


async def browser():
 from playwright.async_api import async_playwright,expect
 async with A.fixture_server()as origin:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   try:
    for width in (390,1280):
     for mode in ('SEKALI','DUA_KALI'):
      ctx=await browser.new_context(viewport={'width':width,'height':844},java_script_enabled=False,reduced_motion='reduce')
      await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_()if q.request.url.startswith(origin+'/')else q.abort())
      page=await ctx.new_page();label=f'{width}-{mode}-plain';old=rr._KLIEN.post;lost_stage='first'if width==390 and mode=='SEKALI'else'draft'if width==1280 and mode=='DUA_KALI'else None
      async def lost(*a,**kw):
       z=await old(*a,**kw)
       if a[0]in('/api/v1/jasa-timbang/simpan-sekali','/api/v1/jasa-timbang/simpan-pertama-dua','/api/v1/timbang-kedua/simpan'):
        assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic browser ACK lost')
       return z
      try:
       await page.goto(origin+PATH+'?mode=native')
       for d in await page.locator('form[data-simpan-luring] details').all():
        if not await d.get_attribute('open'):await d.locator('summary').first.click()
       await page.locator('select[name=supplier_id]').select_option('1');await page.locator('[name=cara_timbang][value='+mode+']').check()
       for n,v in [('berat_kg','5000'if mode=='SEKALI'else'15000'),('jumlah_karung','100'),('tara_lain_kg','1,2345'),('nama_sopir',D.ALIAS if width==1280 else D.newname()),('nomor_polisi',D.N.plate())]:await page.locator('[name='+n+']').fill(v)
       key=await page.locator('[name=kunci]').input_value();await page.screenshot(path=str(OUT/(label+'-first.png')),full_page=True)
       if lost_stage=='first':rr._KLIEN.post=lost
       async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+PATH)as pending:await page.locator('form[data-simpan-luring] button[type=submit]').click()
       z=await pending.value;assert not z.request.headers.get('x-timbangan-kiriman')
       if lost_stage=='first':
        assert z.status==503;await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==key
        before=await D.counts();rr._KLIEN.post=old;await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await D.counts()==before
       else:assert z.status==303 and z.headers.get('x-teraflow-plain-bebas-writer')=='laravel-rust'
       await page.wait_for_url('**/timbangan/transaksi/**');id=P.ident(await receipt(key))
       if mode=='DUA_KALI':
        # The actual operator can reopen the active ticket; no direct Save request.
        await page.goto(origin+'/timbangan/tiket?mode=native');link=page.locator(f'a[href="/timbangan/tiket/{id}"]').first;await expect(link).to_be_visible();await link.click();await page.wait_for_load_state('networkidle')
        fallback=page.locator('noscript a')
        if await fallback.count():await fallback.first.click()
        await page.locator('[name=berat_kg]').fill('5000');draftkey=await page.locator('[name=kunci]').input_value();assert await page.locator('[name=native_receipt_proof]').count()==1
        if lost_stage=='draft':rr._KLIEN.post=lost
        async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value=sementara]').click()
        z=await pending.value
        if lost_stage=='draft':
         assert z.status==503;await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible();assert await page.locator('[name=kunci]').input_value()==draftkey
         before=await D.counts();rr._KLIEN.post=old;await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();assert await D.counts()==before
        else:assert z.status==303
        await page.wait_for_url('**/timbangan/tiket/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle')
        fallback=page.locator('noscript a')
        if await fallback.count():await fallback.first.click()
        await expect(page.locator('form[data-simpan-luring]')).to_be_visible();await page.screenshot(path=str(OUT/(label+'-draft.png')),full_page=True)
        await page.locator('button[value=selesai]').click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*')
       s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['tara_lain_kg']=='1.234'and s['audits'].count('SIMPAN_TIMBANG_1')==1
       assert s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==(mode=='DUA_KALI')
       await page.screenshot(path=str(OUT/(label+'-detail.png')),full_page=True);await page.goto(origin+'/timbangan/transaksi?mode=native')
       await expect(page.locator(f'a[href^="/timbangan/transaksi/{id}"]').first).to_be_visible();await page.screenshot(path=str(OUT/(label+'-history.png')),full_page=True)
       record('nojs-plain-user-form-to-final-detail-history',mode=mode,width=width,lost_stage=lost_stage)
      except Exception:
       await page.screenshot(path=str(OUT/(label+'-failure.png')),full_page=True);(OUT/(label+'-failure.html')).write_text(await page.content());raise
      finally:rr._KLIEN.post=old;await ctx.close()
   finally:await browser.close()


async def edges():
 from sqlalchemy.exc import OperationalError
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for mode in ('SEKALI','DUA_KALI'):
   # Both descriptors genuinely prepared before either unit commits.
   name,plate=D.newname(),D.N.plate()
   p,q=await payload(c,mode,nama_sopir=name,nomor_polisi=plate),await payload(c,mode,nama_sopir=name,nomor_polisi=plate)
   before=await D.counts();plans=[];ready=asyncio.Event();old=rr._KLIEN.post
   async def barrier(*a,**kw):
    plan=json.loads(kw['json']['payload']);assert plan['plain_bebas']and plan['queued']is False and plan.get('new_vehicle')and plan.get('driver_resolution',{}).get('mode')=='new'
    plans.append(plan['key'])
    if len(plans)==2:ready.set()
    await asyncio.wait_for(ready.wait(),5);return await old(*a,**kw)
   rr._KLIEN.post=barrier
   try:zs=await asyncio.gather(post(c,p),post(c,q))
   finally:rr._KLIEN.post=old
   ids=[V.ident(z)for z in zs];assert len(set(ids))==len(set(plans))==2
   after=await D.counts();assert after['drivers']==before['drivers']+1 and after['vehicles']==before['vehicles']+1 and all(after[t]==before[t]+2 for t in ('timbangan_transaksi','timbangan_audit','timbangan_kiriman'))
   for body,id in zip((p,q),ids):assert V.ident(await post(c,body))==id
   assert await D.counts()==after;record('two-prepared-intents-one-master-two-tickets-no-third',mode=mode)
  for stage in ('SEKALI','DUA_KALI','draft','final'):
   id,p=await body_for(c,stage);old=N._commit;os.environ[FLAG]='0'
   async def lost(db):
    await old(db);raise OperationalError('COMMIT',{},OSError('synthetic Native ACK lost after commit'))
   N._commit=lost
   try:z=await post(c,p,id);assert z.status_code==503 and 'Coba lagi kiriman yang sama'in z.text
   finally:N._commit=old;os.environ[FLAG]='1'
   answer=await receipt(p['kunci']);assert answer and answer['tersimpan']
   before=await D.counts();assert V.ident(await post(c,p,id))==P.ident(answer)and await D.counts()==before
   record('compatible-native-commit-ACK-lost-rust-replay',stage=stage)
  for mode in ('SEKALI','DUA_KALI'):
   for fields in ({'berat_kg':'0'},{'jumlah_karung':'-1'},{'tara_lain_kg':'-1'}):
    p=await payload(c,mode);p.update(fields);before=await D.counts()
    os.environ[FLAG]='0'
    try:n=await post(c,p)
    finally:os.environ[FLAG]='1'
    z=await post(c,p);assert z.status_code==n.status_code==303 and 'err='in z.headers['location']and await D.counts()==before and await receipt(p['kunci'])is None
    record('invalid-plain-HTML-Native-response-parity',mode=mode,field=next(iter(fields)))
  for mode in ('SEKALI','DUA_KALI'):
   p=await payload(c,mode,driver='alias',vehicle='new');old=rr._KLIEN.post
   async def stale(*a,**kw):
    async with B.Session()as db:await db.execute(text("UPDATE timbangan_sopir_alias SET sopir_id=913 WHERE kunci_nama='alias sintetis'"));await db.commit()
    return await old(*a,**kw)
   rr._KLIEN.post=stale;before=await D.counts()
   try:z=await post(c,p);assert z.status_code==409 and await D.counts()==before and await receipt(p['kunci'])is None
   finally:
    rr._KLIEN.post=old
    async with B.Session()as db:await db.execute(text("UPDATE timbangan_sopir_alias SET sopir_id=911 WHERE kunci_nama='alias sintetis'"));await db.commit()
   record('confirmed-alias-target-stale-denied',mode=mode)
  # Revocation after signed preflight remains enforced in the DB unit.
  for stage in ('SEKALI','DUA_KALI','draft','final'):
   id,p=await body_for(c,stage);old=rr._KLIEN.post;before=await D.counts()
   async def revoked(*a,**kw):
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
    return await old(*a,**kw)
   rr._KLIEN.post=revoked
   try:z=await post(c,p,id);assert z.status_code==403 and await D.counts()==before and await receipt(p['kunci'])is None
   finally:
    rr._KLIEN.post=old
    async with B.Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   record('authorization-revoked-after-preflight',stage=stage)
  p=await payload(c);before=await D.counts()
  token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={B.security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as foreign:
   foreign.cookies.set(B.security.NAMA_COOKIE,token);z=await post(foreign,p);assert z.status_code==303 and 'ok='not in z.headers.get('location','')and await D.counts()==before
  record('foreign-company-session-denied-before-write')
  # Shared Native receipt decorator regression: internal and byproduct plain stay unchanged.
  import first_external_entry as E
  from app.timbangan.barang_masuk.write import first as first_writer
  from app.timbangan.timbang_kedua.write import writer as second_writer
  for kind in ('GABAH_KERING','MENIR_MASUK'):
   body=await V.F.payload(c,kind);body.update(waktu=V.F.STAMP,nomor_acuan='',berat_acuan_kg='0')
   # Stored identity external rule is read from its catalog by the existing adapter.
   flags=['TERAFLOW_RUST_PLAIN_INCOMING','TERAFLOW_RUST_PLAIN_EXTERNAL_INCOMING'];prior={f:os.getenv(f,'1')for f in flags}
   for f in flags:os.environ[f]='0'
   try:
    z=await V.plain(c,body,kind=kind);id=V.ident(z)
    for action in ('sementara','selesai'):
     sec=await V.second_payload(c,id,aksi=action);z=await V.plain(c,sec,id);V.ident(z)
   finally:
    for f,v in prior.items():os.environ[f]=v
   s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_SEMENTARA')==1
   record('existing-regular-plain-receipt-regression',kind=kind)


async def recovery():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 for mode,ui,width in [('SEKALI','react',1280),('DUA_KALI','native',390)]:
  D.N.ui_flags(ui);sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);origin='http://127.0.0.1:'+str(sock.getsockname()[1])
  log=(OUT/f'old100-{mode}.log').open('w');old=None;server=None;task=None
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bebas_plain_legacy.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'LEGACY_SOURCE':'100'},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2)as probe:
    for _ in range(200):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='6e35d6bf09d1a9c0a3f3fe1b2e77e89fdafe1706';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('exact100 fixture not ready')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await O.D.J.context(browser,origin,width)
    page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     key=await O.O.browser_prepare(page,origin,ui);await page.locator('[name=cara_timbang][value='+mode+']').check();plate=D.N.plate()
     for name,value in [('nomor_polisi',plate),('nama_sopir',D.ALIAS),('berat_kg','5000'if mode=='SEKALI'else'15000'),('waktu',V.F.STAMP)]:await page.locator('[name='+name+']').fill(value)
     doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await D.counts();await ctx.set_offline(True);await page.locator('form[data-simpan-luring] button[type=submit]').click()
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
     pending=(await page.evaluate('window.timbanganLuring.antrean()'))[0];assert pending['kunci']==key and await D.counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None
     server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+PATH)as posted:
      await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await posted.value;assert z.status==200 and z.headers.get('x-teraflow-plain-bebas-writer')is None
     await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
     assert await page.evaluate('window.__fixtureDocument')==doc;answer=await receipt(key);id=P.ident(answer);counts=await D.counts()
     # Replay the exact bytes/headers captured from the actual old document.
     request=z.request;headers={k:v for k,v in(await request.all_headers()).items()if k in ('content-type','x-timbangan-kiriman','x-timbangan-akun','x-timbangan-waktu','x-timbangan-luring')}
     async with httpx.AsyncClient(base_url=origin,trust_env=False)as c:
      A.auth(c);retry=await c.post(PATH,content=request.post_data,headers=headers);assert retry.status_code==200 and retry.json()==answer and await D.counts()==counts
     await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
     if mode=='DUA_KALI':await D.N.finish_ui(page,origin,id,'bebas',ui,plate)
     else:
      await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**');await expect(page.locator('[data-detail-controls]')).to_be_visible();await page.goto(origin+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
     s=await B.snapshot(id);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==1 and not errors,errors
     await page.screenshot(path=str(OUT/f'old100-{mode}-{ui}-{width}-history.png'),full_page=True)
     record('exact100-offline-old-tab-same-document-cutover-replay-full-loop',mode=mode,ui=ui,width=width)
    except Exception:
     await page.screenshot(path=str(OUT/f'old100-{mode}-failure.png'),full_page=True);(OUT/f'old100-{mode}-failure.html').write_text(await page.content());raise
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await asyncio.wait_for(task,12)
   sock.close();log.close()

async def main():
 try:
  await D.seed();await rr.mulai();assert rr._KEMAMPUAN.get('first_bebas_plain_once_v1')
  phase=os.getenv('SAVE_PHASE','api');await globals()[phase]()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,binary_sha256=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest(),production=False),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
