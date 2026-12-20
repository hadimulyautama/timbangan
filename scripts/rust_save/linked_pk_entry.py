"""Stored linked PK detail, synthetic real Native/PF journeys; no live writes."""
from supplier_effective_entry import *
import supplier_effective_entry as S
import transfer_entry as TR
from app.timbangan import transfer_pk as PK
from decimal import Decimal
from app.timbangan.detail.persistence import linked_pk as LP
from app.timbangan.routes import transaksi as NT
async def run():
 results=[]
 def rec(case,**kw):results.append(dict(case=case,**kw));(OUT/f'linked-pk-progress-{C}.json').write_text(json.dumps(results,indent=2))
 os.environ['TERAFLOW_REACT_DETAIL_PK']='1';os.environ['TERAFLOW_REACT_OPERATOR']='1'
 file=ROOT/'tools'/f'linked-pk-{C}.json'
 try:
  p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/linked_pk_peer.py'),env={**os.environ,'LINKED_PK_FIXTURE':str(file)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);out,_=await p.communicate();(OUT/'pk-seed.log').write_bytes(out);assert p.returncode==0,out.decode()[-3000:];journeys=json.loads(file.read_text())
 finally:file.unlink(missing_ok=True)
 cases=[]
 async with S.peer('linked_pk_peer.py')as origin:
  old=KP.settings;old_reader,old_native=LP.settings,NT.settings;KP.settings=replace(old,produksi_api_url=origin,produksi_api_token='synthetic-only',produksi_web_url=origin);LP.settings=replace(LP.settings,produksi_web_url=origin);NT.settings=replace(NT.settings,produksi_web_url=origin)
  try:
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
    A.auth(c)
    for index,j in enumerate(journeys):
     p=await TR.payload(c);p.update(jumlah_karung='1',tara_per_karung_kg='0.25',pengiriman_pk_id=str(j['id']));z=await TR.post(c,p);assert z.status_code==200,z.text;tid=P.ident(z.json());assert z.headers.get('x-teraflow-transfer-first-writer')is None
     same=await TR.post(c,p);assert same.status_code==200 and same.json()==z.json();cases.append(dict(ticket=tid,journey=j['id'],stage=index))
     if index:
      second=await B.payload(c,tid,aksi='selesai',berat_kg='14969.75'if index==1 else'14970.75',jumlah_karung='1',tara_per_karung_kg='0.25',berat_acuan_kg='0',waktu=X.STAMP);z=await B.post(c,tid,second);assert z.status_code==200,z.text
      await PK.sinkron_satu(tid)
    async with Session()as db:
     assert await db.scalar(text('SELECT count(*)FROM internal_transfers'))==1
     assert await db.scalar(text('SELECT sum(berat_kg)FROM internal_transfers'))==30
     assert await db.scalar(text('SELECT count(*)FROM pengiriman_pk_items WHERE internal_transfer_id IS NOT NULL'))==1
    rec('three-real-Native-vehicle-journeys-one-ticket-each-first-retry-same-receipt',stock_mutations=1,stock_kg=30)
    if os.getenv('UJI_LINKED_PRINTS')=='1':
     from linked_prints_probe import seed
     await seed(cases)
    original=KP._minta;peer_calls=[]
    async def forbidden(*args,**kw):peer_calls.append(args);raise AssertionError('Reader must not call PF or synchronize')
    KP._minta=forbidden
    try:
     before=await all_state()
     for row in cases:
      tid=row['ticket'];z=await c.get('/timbangan/api/v1/detail-transfer-pk',params={'id':tid});assert z.status_code==200,z.text;d=z.json();t=d['ticket'];assert d['state']=='detail'and t['linked_pk']['journey_id']==row['journey']and Decimal(t['linked_pk']['source_kg'])==30 and t['linked_pk']['ticket_id']==tid
      expected=(None,'selesai','menunggu_admin')[row['stage']]
      if row['stage']==0:assert t['linked_pk']['sync_status']in(None,'baru') and t['timbang2_kg']is None
      else:assert t['linked_pk']['sync_status']==expected and Decimal(t['berat_barang_kg'])==(30 if row['stage']==1 else 29),t
      assert t['linked_pk']['padi_href']==origin+'/transfer-bertahap?pengiriman='+str(row['journey']);assert z.headers['cache-control']=='private, no-store'and z.headers['x-teraflow-detail-reader']==('laravel-rust'if os.getenv('UJI_LINKED_READERS')=='1'or os.getenv('UJI_LINKED_PRINTS')=='1'else'native-readonly');assert 'harga'not in json.dumps(t['linked_pk'])
      native=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert native.status_code==200 and f'Perjalanan PK #{row["journey"]}'in native.text
      assert(await c.get('/timbangan/api/v1/detail-transfer-pk',params={'id':tid},headers={'x-teraflow-scope':'wrong-company'})).status_code==409
      repeats=await asyncio.gather(*(c.get('/timbangan/api/v1/detail-transfer-pk',params={'id':tid})for _ in range(3)));assert all(z.status_code==200 and z.json()==d for z in repeats)
      rec('PK-local-Native-parity-real-linked-open-finished-admin-parallel-GET',stage=row['stage'],status=t['linked_pk']['sync_status'])
     assert await all_state()==before and not peer_calls;rec('all-business-tables-invariant-no-peer-call-no-callback-on-read',tables=len(before))
     tid=cases[1]['ticket']
     for field,value in [('status_transaksi','VOID'),('status_tiket','DITUTUP_PAKSA'),('linked_empty',None),('wrong_snapshot',None),('manual',None),('bad_route',None)]:
      async with Session()as db:
       t=await db.get(T,tid)
       if field in('status_transaksi','status_tiket'):oldvalue=getattr(t,field);setattr(t,field,value)
       else:
        oldvalue=(t.lintasan_transfer,t.pengiriman_pk_id)
        if field=='manual':t.pengiriman_pk_id=None
        elif field=='bad_route':t.lintasan_transfer={'versi':1,'_pengiriman_pk':{'id':t.pengiriman_pk_id}}
        else:
         route=json.loads(json.dumps(t.lintasan_transfer));route['_pengiriman_pk']={**route['_pengiriman_pk'],'total':None,'items':[]}if field=='linked_empty'else{**route['_pengiriman_pk'],'id':2147483647};t.lintasan_transfer=route
       await db.commit()
      try:
       invariant=await all_state();z=await c.get('/timbangan/api/v1/detail-transfer-pk',params={'id':tid});assert z.status_code==200,z.text;d=z.json()
       if field in('wrong_snapshot','manual','bad_route'):assert d['state']=='native'
       else:
        assert d['state']=='detail'
        if field=='linked_empty':assert d['ticket']['linked_pk']['source_kg']is None and not d['ticket']['linked_pk']['items']
       assert await all_state()==invariant;rec('historical-closed-void-empty-explicit-link-fences',field=field)
      finally:
       async with Session()as db:
        t=await db.get(T,tid)
        if field in('status_transaksi','status_tiket'):setattr(t,field,oldvalue)
        else:t.lintasan_transfer,t.pengiriman_pk_id=oldvalue
        await db.commit()
     from app.timbangan.models import TimbanganPemeriksaan
     async with Session()as db:exam=TimbanganPemeriksaan(transaksi_id=tid);db.add(exam);await db.flush();exam_id=exam.id;await db.commit()
     try:
      invariant=await all_state();z=await c.get('/timbangan/api/v1/detail-transfer-pk',params={'id':tid});assert z.json()['state']=='native'and await all_state()==invariant
     finally:
      async with Session()as db:await db.delete(await db.get(TimbanganPemeriksaan,exam_id));await db.commit()
     rec('historical-inspection-keeps-entire-Native-page')
     for mode in('anonymous','other-company'):
      async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as anon:
       if mode=='other-company':
        claims={'b':1,'company_id':83-C,'ruang_id':f'00000000-0000-4000-8000-{83-C:012}'};token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra=claims);anon.cookies.set(B.security.NAMA_COOKIE,token)
       z=await anon.get('/timbangan/api/v1/detail-transfer-pk',params={'id':tid});assert z.status_code in(303,401,403)and 'linked_pk'not in z.text;rec('no-session-or-other-company-rejected-before-ticket',mode=mode)
     from app.timbangan.main import health
     from starlette.responses import Response
     for flag in('0','1'):
      os.environ['TERAFLOW_REACT_DETAIL_PK']=flag;h=Response();await health(h);assert h.headers['x-teraflow-linked-pk-detail']==('react-ready'if flag=='1'else'native')
      if flag=='0':assert(await c.get('/timbangan/api/v1/detail-transfer-pk',params={'id':tid})).json()['state']=='native';normal=await c.get(f'/timbangan/transaksi/{tid}');assert 'name="teraflow-linked-pk"'not in normal.text
     rec('flag-off-rollback-keeps-Native-route-and-readiness')
     if C==41 and os.getenv('UJI_LINKED_API_ONLY')!='1':
      from playwright.async_api import async_playwright,expect
      async with A.fixture_server()as tf:
       async with async_playwright()as pw:
        browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
         for width in(390,1280):
          ctx=await TR.context(browser,tf,width);page=await ctx.new_page();writes=[];errors=[];read_calls=[];page.on('request',lambda q:writes.append(q.url)if q.method!='GET'else read_calls.append(q.url)if '/api/'in q.url else None);page.on('pageerror',lambda e:errors.append(str(e)))
          try:
           before=await all_state()
           for row in cases:
            tid=row['ticket'];await page.goto(tf+'/timbangan/transaksi');await expect(page.locator(f'[data-riwayat-id="{tid}"]')).to_have_count(1);await page.locator(f'[data-riwayat-id="{tid}"] a[href*="/transaksi/{tid}?"]').first.click();await expect(page.locator(f'[data-detail-linked-pk="{tid}"]')).to_be_visible();await expect(page.get_by_role('region',name='Perjalanan PK tertaut')).to_be_visible();await expect(page.get_by_role('link',name='Buka perjalanan PadiFlow →')).to_have_attribute('href',origin+'/transfer-bertahap?pengiriman='+str(row['journey']));await page.get_by_role('button',name='Perbarui status baca',exact=True).click();await expect(page.get_by_role('button',name='Perbarui status baca',exact=True)).to_be_enabled();await page.get_by_text('Jejak & dokumen',exact=True).first.click();await expect(page.get_by_text('Identitas perjalanan',exact=True)).to_be_visible();assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');await page.screenshot(path=str(OUT/f'linked-pk-{row["stage"]}-{width}.png'),full_page=True)
           assert not writes and not errors and await all_state()==before and not peer_calls,(writes,errors);assert not any(any(x in u for x in('/api/v3/detail','/api/v1/detail-transfer?','/api/v1/detail-pengiriman'))for u in read_calls),read_calls;rec('operator-detail-open-complete-admin-history-HP-desktop-one-reader-GET',width=width,requests=len(read_calls))
          finally:await ctx.close()
        finally:await browser.close()
    finally:KP._minta=original
  finally:KP.settings=old;LP.settings=old_reader;NT.settings=old_native
 return results
