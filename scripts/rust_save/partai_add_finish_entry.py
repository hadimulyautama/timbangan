"""Queued one-reading add and close: Native parity, final receipt and add/close races."""
import os,sys,asyncio,json,uuid,re,hashlib,base64,hmac,socket
from pathlib import Path
from datetime import timedelta
import httpx
from sqlalchemy import text,select
import entry as B
import partai_append_entry as A
ROOT,OUT,C=B.ROOT,B.OUT,B.C
Session,rr,T=B.Session,B.rr,B.TimbanganTransaksi
FLAG='TERAFLOW_RUST_PARTAI_TAMBAH_SELESAI';ENDPOINT='/api/v1/partai/tambah-selesai';results=[]
auth,headers,counts,fixture_server=A.auth,A.headers,A.counts,A.fixture_server
async def ticket(c,**change):return await A.ticket(c,**change)
async def payload(c,id,**opts):return {**await A.payload(c,id),'berat_kg':'70','jumlah_karung':'3','aksi':'selesai',**opts}
async def post(c,id,p,**h):return await c.post(f'/timbangan/partai/{id}',data=p,headers=headers(p,**h))
def record(case,**info):
 results.append(dict(case=case,**info));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',company=C,cases=results,production=False),indent=2))
async def state(id):
 d=await A.state(id);d.pop('timbang2_waktu_sistem',None)
 async with Session() as db:
  t=await db.get(T,id)
  if t.status_tiket=='SELESAI':assert t.timbang2_waktu_sistem is not None and t.timbang2_waktu_sistem.tzinfo is not None
  d['audits']=[dict(aksi=a.aksi,ringkasan=a.ringkasan,sesudah=json.loads(a.nilai_sesudah)) for a in (await db.scalars(select(B.TimbanganAudit).where(B.TimbanganAudit.aksi=='SELESAI_PARTAI',B.TimbanganAudit.entitas_id==t.kode).order_by(B.TimbanganAudit.id))).all()]
 return d
async def physical(id):
 async with Session() as db:return json.loads(await db.scalar(text("SELECT coalesce(jsonb_agg(to_jsonb(s) ORDER BY urutan,id),'[]'::jsonb)::text FROM timbangan_penimbangan s WHERE transaksi_id=:id"),{'id':id}))
outside=A.outside
async def append(c,id,kg='70',**opts):
 p=await A.payload(c,id,berat_kg=kg,**opts);return await A.post(c,id,p,**{'x-timbangan-waktu':(B.sekarang()-timedelta(minutes=5)).isoformat()})
def resign(kw):
 from app.timbangan.partai_form.write.add_finish import proof
 p=json.loads(kw['json']['payload']);kw['headers']=proof({'actor':p['actor'],'role':p['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
async def transactions():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
  auth(c);stamp=(B.sekarang()-timedelta(minutes=1)).isoformat()
  for variant in ['default','decimal-tara','over-single-lift-capacity','recompute-historical-total','across-calendar-day','half-milligram','decimal-rounding']:
   a,b=await ticket(c,berat_kg='400' if variant=='over-single-lift-capacity' else '12,345'),await ticket(c,berat_kg='400' if variant=='over-single-lift-capacity' else '12,345')
   if variant=='over-single-lift-capacity':
    assert (await append(c,a,'400')).status_code==200 and (await append(c,b,'400')).status_code==200
   async with Session() as db:
    x,y=await db.get(T,a),await db.get(T,b);y.timbang1_waktu=x.timbang1_waktu
    for first,second in zip(x.penimbangan,y.penimbangan):second.waktu=first.waktu
    for t in [x,y]:
     if variant=='decimal-tara':
      t.tara_lain_kg=1.111;m=t.muatan[0];m.tara_per_karung_kg=.1234;m.berat_acuan_kg=10;rule=json.loads(t.aturan_snapshot);rule['tara_tetap_kg']=.375;t.aturan_snapshot=json.dumps(rule)
     if variant=='recompute-historical-total':t.timbang1_kg=99
     if variant=='across-calendar-day':
      t.timbang1_waktu-=timedelta(days=1);t.tanggal=t.timbang1_waktu.date()
      for reading in t.penimbangan:reading.waktu-=timedelta(days=1)
    await db.commit()
   opts={'berat_kg':{'half-milligram':'0,0005','decimal-rounding':'123,4567'}.get(variant,'70')}
   p,q=await payload(c,a,**opts),await payload(c,b,**opts);raw=await physical(b);os.environ[FLAG]='0';x=await post(c,a,p,**{'x-timbangan-waktu':stamp});os.environ[FLAG]='1';y=await post(c,b,q,**{'x-timbangan-waktu':stamp});assert x.status_code==y.status_code==200 and y.headers.get('x-teraflow-partai-add-finish-writer')=='laravel-rust',(x.status_code,x.text,y.status_code,y.text)
   left,right=await state(a),await state(b);assert left==right,(variant,left,right);assert len(right['audits'])==1 and right['status_tiket']=='SELESAI' and (await physical(b))[:-1]==raw
   assert (await A.state(a))['audits']==(await A.state(b))['audits'],(variant,(await A.state(a))['audits'],(await A.state(b))['audits'])
   if variant=='over-single-lift-capacity':assert float(right['timbang1_kg'])==870
   record('native-rust-finish-parity',variant=variant,exact_snapshot_equal=True,one_final_audit=True,original_readings_unchanged=True)
  for raw_value in ['0','-1','501','nan','inf']:
   id=await ticket(c);p=await payload(c,id,berat_kg=raw_value);before=await counts();z=await post(c,id,p);assert z.status_code==422 and await counts()==before,(raw_value,z.status_code,z.text);record('invalid-final-reading-no-write',raw=raw_value)
  id=await ticket(c);p=await payload(c,id,berat_kg='');z=await post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-finish-writer')=='laravel-rust' and z.headers.get('x-teraflow-partai-add-finish-writer') is None and len(await physical(id))==1;record('unchanged75-empty-close-selector')
  id=await ticket(c);p=await A.payload(c,id);z=await A.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-writer')=='laravel-rust' and len(await physical(id))==2;record('unchanged74-append-selector')
  id=await ticket(c)
  for qty in ['', '0','-1','1,5','nan']:
   p=await payload(c,id,jumlah_karung=qty);before=await counts();old=await state(id);z=await post(c,id,p);assert z.status_code==422 and await counts()==before and await state(id)==old,(qty,z.status_code,z.text);record('invalid-karung-no-write',value=qty,http=422)
  p=await payload(c,id);before=await counts();raw=await physical(id);zs=await asyncio.gather(*(post(c,id,p) for _ in range(4)));assert all(z.status_code==200 and z.json()==zs[0].json() for z in zs),[(z.status_code,z.text)for z in zs];after=await counts();assert after['timbangan_audit']==before['timbangan_audit']+2 and after['timbangan_transaksi']==before['timbangan_transaksi'] and after['timbangan_penimbangan']==before['timbangan_penimbangan']+1 and (await physical(id))[:-1]==raw
  assert (await post(c,id,{**p,'jumlah_karung':'4'})).status_code==409 and await counts()==after
  os.environ[FLAG]='0';z=await post(c,id,p);os.environ[FLAG]='1';assert z.status_code==200 and z.json()==zs[0].json() and await counts()==after
  f=ROOT/'tools'/f'finish-rollback-{C}.json';f.write_text(json.dumps(dict(id=id,payload=p,answer=zs[0].json())))
  try:
   proc=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_add_finish_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release75-reader')});assert await proc.wait()==0
  finally:f.unlink(missing_ok=True)
  assert await counts()==after;record('identical-parallel-conflict-flag-exact75-replay',parallel=4,one_final_audit=True)
  id=await ticket(c);p,q=await payload(c,id),await payload(c,id);zs=await asyncio.gather(post(c,id,p),post(c,id,q));assert sorted(z.status_code for z in zs)==[200,409],[(z.status_code,z.text)for z in zs]
  loser=p if zs[0].status_code!=200 else q;z=await post(c,id,loser);assert z.status_code==422 and len((await state(id))['audits'])==1;record('two-close-intents-one-final-change',one_final_audit=True,loser_cannot_refinalize=True)
  ids=[await ticket(c),await ticket(c)];ps=[await payload(c,i) for i in ids];before=await counts();zs=await asyncio.gather(*(post(c,i,p) for i,p in zip(ids,ps)));assert all(z.status_code==200 for z in zs) and zs[0].json()['tujuan']!=zs[1].json()['tujuan'];after=await counts();assert after['timbangan_audit']==before['timbangan_audit']+4 and after['timbangan_transaksi']==before['timbangan_transaksi']
  retries=await asyncio.gather(*(post(c,i,p) for i,p in zip(ids,ps)));assert all(z.status_code==200 and z.json()==first.json() for z,first in zip(retries,zs)) and await counts()==after;record('two-distinct-tickets-finish-replay-own-result',no_fuzzy_merge=True,no_new_ticket=True)
  id=await ticket(c);p=await payload(c,id);original=rr._KLIEN.post
  async def lost(*args,**kw):
   z=await original(*args,**kw)
   if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK lost')
   return z
  rr._KLIEN.post=lost
  try:z=await post(c,id,p);assert z.status_code==503,z.text
  finally:rr._KLIEN.post=original
  before=await counts();z=await post(c,id,p);assert z.status_code==200 and await counts()==before and len((await state(id))['audits'])==1;record('committed-ack-lost',initial_http=503,retry_http=200,one_final_audit=True)
  id=await ticket(c);p=await payload(c,id);before=await counts();old=await state(id);raw=await physical(id)
  async with Session() as db:
   await db.execute(text("CREATE FUNCTION fixture_fail_final() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='SELESAI_PARTAI' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_final()'));await db.commit()
  try:z=await post(c,id,p);assert z.status_code==503 and await counts()==before and await state(id)==old and await physical(id)==raw,z.text
  finally:
   async with Session() as db:await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_final()'));await db.commit()
  assert (await post(c,id,p)).status_code==200;record('rollback-final-fields-cargo-audit-process-receipt',same_key_retry=True)
  for label in ['ticket','config','access']:
   id=await ticket(c);p=await payload(c,id);before=await counts();original=rr._KLIEN.post
   sql,restore,expected={'ticket':(f'UPDATE timbangan_transaksi SET terkunci=true WHERE id={id}',f'UPDATE timbangan_transaksi SET terkunci=false WHERE id={id}',409),'config':("INSERT INTO timbangan_config(kunci,nilai) VALUES('kapasitas_timbangan_kecil_kg','100')","DELETE FROM timbangan_config WHERE kunci='kapasitas_timbangan_kecil_kg'",409),'access':(f"UPDATE hmu_member_products SET aktif=false WHERE company_id={C} AND user_id=1 AND produk='teraflow'",f"UPDATE hmu_member_products SET aktif=true WHERE company_id={C} AND user_id=1 AND produk='teraflow'",403)}[label]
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
  id=await ticket(c);p=await payload(c,id);before=await counts();original=rr._KLIEN.post
  async def foreign(*args,**kw):
   if args[0]==ENDPOINT:
    raw=kw['headers']['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((4-len(raw)%4)%4)));claim['company_id']=C+1;raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=');kw['headers']={'x-riwayat-proof':raw,'x-riwayat-signature':base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')}
   return await original(*args,**kw)
  rr._KLIEN.post=foreign
  try:z=await post(c,id,p);assert z.status_code==403 and await counts()==before,z.text
  finally:rr._KLIEN.post=original
  record('foreign-company-envelope-rejected',http=403)
  id=await ticket(c);p=await payload(c,id);protected=await outside();assert (await post(c,id,p)).status_code==200 and await outside()==protected;record('populated-padiflow-and-physical-rows-unchanged',outside_tables=len(protected),no_new_ticket_or_number=True)
  id=await ticket(c);p=await payload(c,id);before=await counts();z=await c.post(f'/timbangan/partai/{id}',data=p);assert z.status_code==303 and z.headers.get('x-teraflow-partai-add-finish-writer') is None and len((await state(id))['audits'])==1;record('no-queue-close-stays-native',http=303)
  id=await ticket(c);p=await payload(c,id);p.pop('berat_kg');p['berat_kg']=['30','40'];before=await counts();z=await post(c,id,p);after=await counts();assert z.status_code==200 and z.headers.get('x-teraflow-partai-add-finish-writer') is None and after['timbangan_penimbangan']==before['timbangan_penimbangan']+2 and after['timbangan_audit']==before['timbangan_audit']+2 and len((await state(id))['audits'])==1;record('multi-reading-add-close-stays-native',one_append_and_one_final_audit=True)
  # Deterministic races use the actual independent#74 append HTTP writer.
  id=await ticket(c);p=await payload(c,id);original=rr._KLIEN.post;done=False
  async def add_wins(*args,**kw):
   nonlocal done
   if args[0]==ENDPOINT and not done:done=True;z=await append(c,id);assert z.status_code==200,z.text;resign(kw)
   return await original(*args,**kw)
  rr._KLIEN.post=add_wins
  try:z=await post(c,id,p);assert z.status_code==409,z.text
  finally:rr._KLIEN.post=original
  assert (await state(id))['status_tiket']=='TERBUKA' and (await post(c,id,p)).status_code==200;snap=await state(id);assert len(snap['steps'])==3 and len(snap['audits'])==1 and float(snap['timbang1_kg'])==152.345;record('append-wins-close-stale-then-same-key-finish',initial_http=409,one_final_audit=True,all_readings_in_final=True)
  id=await ticket(c);finish=await payload(c,id);add=await A.payload(c,id);original=rr._KLIEN.post;done=False
  async def close_wins(*args,**kw):
   nonlocal done
   if args[0]=='/api/v1/partai/tambah-sementara' and not done:
    done=True;z=await post(c,id,finish);assert z.status_code==200,z.text
    from app.timbangan.partai_form.write.writer import proof
    plan=json.loads(kw['json']['payload']);kw['headers']=proof({'actor':plan['actor'],'role':plan['role'],'digest':hashlib.sha256(kw['json']['payload'].encode()).hexdigest()})
   return await original(*args,**kw)
  rr._KLIEN.post=close_wins
  try:z=await A.post(c,id,add);assert z.status_code==409,z.text
  finally:rr._KLIEN.post=original
  assert (await A.post(c,id,add)).status_code==422;snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1;record('close-wins-append-rejected-after-final',one_final_audit=True,late_weight_not_silently_saved=True)
  id=await ticket(c);p=await payload(c,id);original=rr._KLIEN.post;done=False
  async def old_queued_wins(*args,**kw):
   nonlocal done
   if args[0]==ENDPOINT and not done:
    done=True;os.environ[FLAG]='0'
    try:z=await post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-partai-add-finish-writer') is None,z.text
    finally:os.environ[FLAG]='1'
    resign(kw)
   return await original(*args,**kw)
  rr._KLIEN.post=old_queued_wins
  try:z=await post(c,id,p);assert z.status_code==200,z.text
  finally:rr._KLIEN.post=original
  assert len((await state(id))['audits'])==1;record('native-queued-close-commits-after-preflight',same_receipt=True,one_final_audit=True)
  # A plain legacy close has no receipt or intent link: do not invent confirmation.
  id=await ticket(c);p=await payload(c,id);original=rr._KLIEN.post;done=False
  async def old_plain_wins(*args,**kw):
   nonlocal done
   if args[0]==ENDPOINT and not done:done=True;z=await c.post(f'/timbangan/partai/{id}',data=p);assert z.status_code==303,z.text;resign(kw)
   return await original(*args,**kw)
  rr._KLIEN.post=old_plain_wins
  try:z=await post(c,id,p);assert z.status_code==409,z.text
  finally:rr._KLIEN.post=original
  assert (await post(c,id,p)).status_code==422 and len((await state(id))['audits'])==1;record('legacy-plain-close-no-receipt-boundary',stale_http=409,retry_http=422,closed_detail_readable=True,no_invented_intent_confirmation=True)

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
     os.environ['TERAFLOW_REACT_PARTAI_FORM']='1' if mode=='react' else '0';id=await ticket(c);before=await counts();ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda q:q.abort());await ctx.route('https://fonts.gstatic.com/**',lambda q:q.abort());await ctx.route('**/*',lambda q:q.continue_() if q.request.url.startswith(origin+'/') else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     try:
      key=await browser_prepare(page,origin,id);await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-partai-form.png'),full_page=True)
      async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.locator('button[value="selesai"]').click()
      z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-partai-add-finish-writer')=='laravel-rust',(z.status,await z.text());assert (await z.json())['kunci']==key;await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible();snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1 and snap['status_tiket']=='SELESAI';await expect(page.locator('body')).to_contain_text('Timbangan selesai.');after=await counts();assert after['timbangan_transaksi']==before['timbangan_transaksi'] and after['timbangan_audit']==before['timbangan_audit']+2
      await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-partai-final.png'),full_page=True);await expect(page.locator('#pembuka')).not_to_be_visible();await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-partai-detail.png'),full_page=True);await page.goto(origin+'/timbangan/transaksi?tab=partai');await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1);assert not errors,errors;profiles.append(dict(mode=mode,width=width,one_ticket_one_final_audit=True,key_preserved=True));(OUT/f'profile-results-{C}.json').write_text(json.dumps(dict(outcome='IN_PROGRESS',profiles=profiles),indent=2))
     except Exception:
      await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True);(OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content());raise
     finally:await ctx.close()
    if C==41:
     os.environ['TERAFLOW_REACT_PARTAI_FORM']='0';id=await ticket(c);ctx=await browser.new_context(viewport={'width':390,'height':844},java_script_enabled=False);await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);page=await ctx.new_page()
     try:
      await page.goto(origin+f'/timbangan/partai/{id}?mode=native');await page.locator('[name="berat_kg"]').fill('70');await page.locator('[name="jumlah_karung"]').fill('3')
      async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.locator('button[value="selesai"]').click()
      z=await pending.value;assert z.status==303 and z.headers.get('x-teraflow-partai-add-finish-writer') is None;await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1;record('partai-finish-no-js-native-browser',width=390,one_final_audit=True)
     finally:await ctx.close()
   finally:await browser.close()
 record('partai-operator-active-finish-detail-history',profiles=profiles,physical_scale=False)
async def ack_browser():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 os.environ['TERAFLOW_REACT_PARTAI_FORM']='1'
 async with fixture_server() as origin,httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
  auth(c);id=await ticket(c)
  async with async_playwright() as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('**/*',lambda q:q.continue_() if q.request.url.startswith(origin+'/') else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept());original=rr._KLIEN.post
   try:
    key=await browser_prepare(page,origin,id);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
    async def lost(*args,**kw):
     z=await original(*args,**kw)
     if args[0]==ENDPOINT:assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic committed ACK loss')
     return z
    rr._KLIEN.post=lost
    async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.locator('button[value="selesai"]').click()
    z=await pending.value;assert z.status==503;rr._KLIEN.post=original;await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible();before=await counts();assert await page.evaluate('window.__fixtureDocument')==doc
    q=await page.evaluate('window.timbanganLuring.antrean()');assert len(q)==1 and q[0]['kunci']==key;await page.screenshot(path=str(OUT/'partai-ack-pending.png'),full_page=True)
    async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
    z=await pending.value;assert z.status==200 and (await z.json())['kunci']==key and await counts()==before;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await expect(page.locator(f'[data-detail-controls],[data-detail-ticket="{id}"]').first).to_be_visible();await expect(page.locator('#pembuka')).not_to_be_visible();snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1;await page.screenshot(path=str(OUT/'partai-ack-confirmed.png'),full_page=True);record('partai-finish-mobile-ack-loss-manual-sync',width=390,initial_http=503,retry_http=200,same_key=True,one_final_audit=True)
   finally:rr._KLIEN.post=original;await ctx.close();await browser.close()

async def old_queue_cutover():
 from playwright.async_api import async_playwright,expect
 import uvicorn
 async def candidate_build():return {'commit':'candidate-private'}
 B.app.add_api_route('/__fixture_build',candidate_build)
 for mode,width in [('native',390),('react',1280)]:
  os.environ['TERAFLOW_REACT_PARTAI_FORM']='1' if mode=='react' else '0'
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:auth(c);id=await ticket(c)
  sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False);sock.set_inheritable(True);origin='http://127.0.0.1:'+str(sock.getsockname()[1]);old=None;server=None;task=None;log=(OUT/f'cutover-old75-{mode}.log').open('w')
  try:
   old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/partai_add_finish_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release75-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
   async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as probe:
    for _ in range(150):
     try:
      z=await probe.get('/__fixture_build')
      if z.status_code==200:assert z.json()['commit']=='b35bb5b3bd00fc91f97f20eeb9c620fe158cd53f';break
     except httpx.HTTPError:pass
     assert old.returncode is None;await asyncio.sleep(.05)
    else:raise AssertionError('old75 server did not start')
   async with async_playwright() as pw:
    browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)]);await ctx.route('https://fonts.googleapis.com/**',lambda q:q.abort());await ctx.route('https://fonts.gstatic.com/**',lambda q:q.abort());await ctx.route('**/*',lambda q:q.continue_() if q.request.url.startswith(origin+'/') else q.abort());page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
    try:
     key=await browser_prepare(page,origin,id);doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()');before=await counts();protected=await outside();await ctx.set_offline(True);await page.locator('button[value="selesai"]').click();await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}");assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key and await counts()==before
     old.terminate();await asyncio.wait_for(old.wait(),12);old=None;server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
     while not server.started:await asyncio.sleep(.02)
     async with httpx.AsyncClient(base_url=origin,trust_env=False) as probe:assert (await probe.get('/__fixture_build')).json()['commit']=='candidate-private'
     async with page.expect_response(lambda q:q.request.method=='POST' and q.url==origin+f'/timbangan/partai/{id}') as pending:await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
     z=await pending.value;assert z.status==200 and z.headers.get('x-teraflow-partai-add-finish-writer')=='laravel-rust',(z.status,await z.text());assert (await z.json())['kunci']==key;await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}");assert await page.evaluate('window.__fixtureDocument')==doc and await outside()==protected
     after=await counts();assert after['timbangan_transaksi']==before['timbangan_transaksi'] and after['timbangan_penimbangan']==before['timbangan_penimbangan']+1 and after['timbangan_audit']==before['timbangan_audit']+2
     snap=await state(id);assert len(snap['steps'])==2 and len(snap['audits'])==1;await page.screenshot(path=str(OUT/f'cutover-{mode}-{width}-same-tab-confirmed.png'),full_page=True);await page.get_by_role('link',name='Buka hasil',exact=True).first.click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');record('exact75-partai-finish-offline-same-tab-cutover',old_commit='b35bb5b3bd00fc91f97f20eeb9c620fe158cd53f',mode=mode,width=width,old_source_local_binary_bundle=True,same_origin_document_key=True,one_ticket_one_final_audit=True)
    finally:await ctx.close();await browser.close()
  finally:
   if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
   if server:server.should_exit=True
   if task:await task
   log.close();sock.close()
async def recovery():
 await ack_browser();await old_queue_cutover()

async def main():
 try:
  await A.seed();await rr.mulai();assert rr._KEMAMPUAN.get('partai_add_finish_save_v1') is True
  phase=os.getenv('SAVE_PHASE','transactions')
  if phase=='browser':await browser_flow()
  elif phase=='recovery':await recovery()
  elif phase=='cutover':await old_queue_cutover()
  else:await transactions()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False),indent=2))
 finally:await rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
