"""Native CSS release gate only; actual Linux images and owned synthetic DB.
No physical device, production endpoint, real identity, or transaction writer.
"""
import asyncio,hashlib,json,os,re,subprocess,uuid
from pathlib import Path
from urllib.parse import urlencode,urlsplit
import httpx
BASE='6c91d99f967e6ad4b612a8fcb3dbd609ac3d10c2'
FIX=':is([data-rh-filter],[data-rh-guide],[data-rh-guide-fallback])[hidden]{display:none!important}'
def docker(*args):
 r=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=90)
 assert r.returncode==0,r.stderr[-900:]
 return r.stdout.strip()
def monitoring_interaction(method,url,body,origin,batch_type):
 # The unchanged Native activity recorder sends metadata after trusted
 # keyboard/pointer input. Validate its exact contract; never ignore a
 # transaction POST or a galat_browser event.
 if method!='POST'or url!=origin+'/timbangan/monitoring/aktivitas':return None
 try:
  batch=batch_type.model_validate(json.loads(body))
  if not re.fullmatch('[0-9a-f]{64}',batch.cap):return None
  if any(e.jenis!='interaksi'or e.layar!='lainnya'or e.kode!=''for e in batch.kejadian):return None
  return {'path':'/timbangan/monitoring/aktivitas','events':len(batch.kejadian),'kind':'interaksi','screen':'lainnya'}
 except (ValueError,TypeError):return None
async def browser_matrix(origin,cookie,root,company):
 from playwright.async_api import async_playwright
 from app.timbangan.monitoring import Batch
 checks=[]
 async with async_playwright()as p:
  browser=await p.webkit.launch(headless=True)
  try:
   for width in (320,1440):
    for mode in ('normal','no-js','no-dialog'):
     for active in (False,True):
      context=await browser.new_context(viewport={'width':width,'height':900},java_script_enabled=mode!='no-js',service_workers='block')
      await context.add_cookies([{'name':'timbangan_sesi','value':cookie,'url':origin}]);page=await context.new_page();errors=[];writes=[];metadata=[]
      page.on('pageerror',lambda e:errors.append(str(e)))
      def record(q):
       if q.method in ('GET','HEAD','OPTIONS'):return
       event=monitoring_interaction(q.method,q.url,q.post_data,origin,Batch)
       if event is None:writes.append(q.url)
       else:metadata.append(event)
      page.on('request',record)
      await page.route('https://fonts.googleapis.com/**',lambda route:route.fulfill(status=503,body='External font disabled in fixture'))
      await page.route('https://fonts.gstatic.com/**',lambda route:route.fulfill(status=503,body='External font disabled in fixture'))
      if mode!='no-js':await page.add_init_script("window.__historyRefreshes=0;addEventListener('teraflow:data',()=>window.__historyRefreshes++)")
      if mode=='no-dialog':await page.add_init_script('HTMLDialogElement.prototype.showModal=undefined')
      query=urlencode({'arah':'MASUK','tiket':'TERBUKA','cari':f'Company{company}'})if active else''
      response=await page.goto(origin+'/timbangan/transaksi'+('?' +query if query else''));assert response.status==200
      await page.get_by_role('heading',name='Riwayat Timbang',exact=True).wait_for()
      filters=page.locator('[data-rh-filter]');summary=page.locator('#rh-filters>summary');guide=page.locator('[data-rh-guide]');fallback=page.locator('[data-rh-guide-fallback]>summary')
      if mode!='no-js':
       # Exercise the changed UI lifecycle deterministically with real
       # authenticated HTML GETs and the unchanged Native morph primitives.
       # SSE delivery latency is a separate contract and is not changed here.
       for _ in range(2):
        await page.evaluate('''async()=>{
          const response=await fetch(location.href,{credentials:'same-origin',cache:'no-store'});
          if(!response.ok||response.redirected)throw Error('Native refresh GET failed');
          const doc=new DOMParser().parseFromString(await response.text(),'text/html');
          const root=document.querySelector('.bingkai'),fresh=doc.querySelector('.bingkai');
          if(!root||!fresh||doc.body.dataset.akunId!==document.body.dataset.akunId)throw Error('Native refresh identity changed');
          const state=KEADAAN_BACA.ambil(root);
          KEADAAN_BACA.tukar(root,fresh);KEADAAN_BACA.pulihkan(root,state);
          dispatchEvent(new Event('teraflow:data'));
        }''')
       assert await page.evaluate('window.__historyRefreshes>=2')
      state=await page.locator('[data-rh-filter],#rh-filters>summary,[data-rh-guide],[data-rh-guide-fallback]').evaluate_all('(nodes)=>nodes.map(e=>({tag:e.tagName,hidden:e.hidden,display:getComputedStyle(e).display,html:e.outerHTML}))')
      (root/'controls-current-state.json').write_text(json.dumps(dict(width=width,mode=mode,active=active,state=state),indent=2)+'\n')
      await page.screenshot(path=str(root/'controls-current-state.png'),full_page=True)
      assert int(await filters.is_visible())+int(await summary.is_visible())==1,state
      assert int(await guide.is_visible())+int(await fallback.is_visible())==1
      opener=filters if await filters.is_visible()else summary
      if await page.locator('#rh-filters').get_attribute('open')is not None:await opener.click()
      await opener.focus();await page.keyboard.press('Space');await page.get_by_label('Dari',exact=True).wait_for()
      assert await page.get_by_role('button',name='Terapkan filter',exact=True).is_visible()
      if active:
       assert await page.locator('select[name=arah]').input_value()=='MASUK'
       assert await page.locator('select[name=tiket]').input_value()=='TERBUKA'
       assert await page.locator('form.rh-form input[type=search][name=cari]').input_value()==f'Company{company}'
      await (guide if await guide.is_visible()else fallback).click()
      if mode=='normal':
       await page.get_by_role('dialog').wait_for();await page.keyboard.press('Escape');assert await guide.evaluate('(e)=>e===document.activeElement')
      else:assert await page.get_by_text('Daftar menampilkan semua petugas, terbaru dahulu.',exact=False).is_visible()
      await page.screenshot(path=str(root/f'controls-{width}-{mode}-{active}.png'),full_page=True)
      refreshes=await page.evaluate('window.__historyRefreshes||0')
      await context.close();assert not writes and not errors and len(metadata)<=1,(writes,errors,metadata)
      checks.append(dict(width=width,mode=mode,active_filters=active,filter_openers=1,guide_openers=1,explicit_native_get_morphs=0 if mode=='no-js'else 2,native_refresh_events=refreshes,business_writes=writes,monitoring_metadata=metadata,pageerrors=errors))
      (root/'controls-runtime-browser.json').write_text(json.dumps(dict(passed=True,profiles=checks,company=company,production=False),indent=2)+'\n')
  finally:await browser.close()
async def run_images(root,security,company,fingerprint):
 if company!=41:
  (root/'controls-company42.json').write_text(json.dumps({'image_repeated':False,'reason':'CSS has no authorization/data change; prior two-company policy proof reused','production':False},indent=2)+'\n');return
 u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_rekap_')
 private=Path(os.environ['FIXTURE_PRIVATE']);assert private.is_dir()
 path=private/'controls-image.env'
 allowed=['DATABASE_URL','TIMBANGAN_SECRET_KEY','SECRET_KEY','HMU_COMPANY_ID','HMU_RUANG_DATA','HMU_SESI_LAMA_SAMPAI','APP_TIMEZONE','PRODUKSI_API_URL','PRODUKSI_WEB_URL','PRODUKSI_API_TOKEN','INTERNAL_API_TOKEN']
 path.write_text('\n'.join(k+'='+os.environ[k]for k in allowed)+'\nCONSOLE_WEBSITE_URL=\nKLEDO_API_KEY=\nPORT=18080\n');path.chmod(0o600)
 cycles=[];before=await fingerprint()
 try:
  for image,expected in [('tf-rekap-baseline',BASE),('tf-rekap-candidate',os.environ['GITHUB_SHA']),('tf-rekap-baseline',BASE)]:
   name='uji-history-controls-'+uuid.uuid4().hex[:12];cid=None
   try:
    cid=docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(path),image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
    origin='http://127.0.0.1:18080';cookie=security.buat_token_bersama(12,versi=1)
    async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=10,cookies={security.NAMA_COOKIE:cookie})as c:
     for _ in range(150):
      try:
       h=await c.get('/health')
       if h.status_code==200 and h.json()['status']=='ok':break
      except httpx.HTTPError:pass
      await asyncio.sleep(.2)
     else:raise AssertionError('Image startup timeout')
     assert h.json()['build']['commit']==expected and h.json()['skema']['selaras']
     docker('exec',name,'python','-c',"from pathlib import Path;assert not Path('/app/scripts/rust_rekap').exists()")
     css=await c.get('/timbangan/static/riwayat-kontrol.css');assert css.status_code==200
     candidate=image.endswith('candidate');assert (FIX in css.text)==candidate
     page=await c.get('/timbangan/transaksi');assert page.status_code==200 and 'Riwayat Timbang'in page.text
     version='141'if candidate else'140';assert f'riwayat-kontrol.css?v={version}'in page.text
     async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=10)as anon:assert(await anon.get('/timbangan/api/v1/rekap')).status_code==401
     if candidate:await browser_matrix(origin,cookie,root,company)
     cycles.append(dict(image=image,image_id=docker('image','inspect',image,'--format','{{.Id}}'),commit=expected,health=True,private_api_unauthorized=401,css_sha256=hashlib.sha256(css.content).hexdigest(),asset_version=version))
   finally:
    # This UUID name belongs only to this rehearsal. Even failed startup or
    # log collection cannot leave its container running on the fixture host.
    assert name.startswith('uji-history-controls-')
    exists=subprocess.run(['docker','inspect',name],capture_output=True,text=True,timeout=15).returncode==0
    if exists:
     try:
      result=subprocess.run(['docker','logs',name],capture_output=True,text=True,timeout=20)
      (root/(name+'.log')).write_text(result.stdout+result.stderr)
     finally:docker('rm','--force',name)
  after=await fingerprint();assert set(before)==set(after)
  changed={t for t in before if before[t]!=after[t]};allowed={'hmu_monitoring_sources','hmu_usage_events','timbangan_akun','kantor_heartbeat'}
  assert changed<=allowed,changed
  (root/'controls-image-recovery.json').write_text(json.dumps(dict(passed=True,cycles=cycles,rollback='v140 source rebuild; official historical Railway deployment retained separately',company=company,business_unchanged=True,metadata_tables_changed=sorted(changed),production=False),indent=2)+'\n')
 finally:path.unlink(missing_ok=True)
