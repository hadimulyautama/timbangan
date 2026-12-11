"""Targeted shell image and v141 source-rebuild recovery; no publication."""
import asyncio,json,os,subprocess,sys,uuid
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from sqlalchemy import text
from history_controls_image import docker
BASE='5a47815fdd698626edb05ddbea055280ca2683e3'
async def run_images(root,security,company,fingerprint,session):
 if company!=41:
  (root/'shell-company42.json').write_text(json.dumps({'image_repeated':False,'reason':'No identity/query/domain changes; role/foreign-company browser checks run in company41; prior authorization proof reused','production':False})+'\n')
  return
 u=urlsplit(os.environ['DATABASE_URL']);assert u.hostname=='127.0.0.1'and u.path.startswith('/uji_rekap_')
 async with session()as db:
  await db.execute(text("UPDATE timbangan_transaksi SET cara_timbang='PARTAI' WHERE kode LIKE :prefix"),{'prefix':'C41-ROW-%'});await db.commit()
 private=Path(os.environ['FIXTURE_PRIVATE']);assert private.is_dir();path=private/'shell-image.env'
 allowed=['DATABASE_URL','TIMBANGAN_SECRET_KEY','SECRET_KEY','HMU_COMPANY_ID','HMU_RUANG_DATA','HMU_SESI_LAMA_SAMPAI','APP_TIMEZONE','PRODUKSI_API_URL','PRODUKSI_WEB_URL','PRODUKSI_API_TOKEN','INTERNAL_API_TOKEN']
 path.write_text('\n'.join(k+'='+os.environ[k]for k in allowed)+'\nCONSOLE_WEBSITE_URL=\nKLEDO_API_KEY=\nPORT=18080\n');path.chmod(0o600)
 cycles=[];owned=[];before=await fingerprint()
 try:
  for image,expected in [('tf-rekap-baseline',BASE),('tf-rekap-candidate',os.environ['GITHUB_SHA']),('tf-rekap-baseline',BASE)]:
   name='uji-canonical-shell-'+uuid.uuid4().hex[:12]
   owned.append(name);(root/'shell-owned-containers.json').write_text(json.dumps(owned)+'\n')
   try:
    docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(path),image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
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
     candidate=image.endswith('candidate')
     for url in ['/timbangan/tiket?tab=partai','/timbangan/laporan']:
      page=await c.get(url);assert page.status_code==200
      assert ('name="teraflow-company"'in page.text)==candidate
     async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=10)as anon:assert(await anon.get('/timbangan/api/v1/rekap')).status_code==401
     if candidate:
      for browser in ('webkit','chromium'):
       evidence=root/browser;evidence.mkdir(exist_ok=True)
       env={**os.environ,'TF_SHELL_ORIGIN':origin,'TF_SHELL_MODE':'candidate','TF_SHELL_ENGINE':browser,'TF_SHELL_IMAGE_SMOKE':'1','UJI_REKAP_OUT':str(evidence)}
       with(evidence/'browser.log').open('w')as log:result=subprocess.run([sys.executable,str(Path(__file__).with_name('canonical_shell_browser.py'))],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=240)
       assert result.returncode==0,'See '+browser+'/browser.log'
       proof=json.loads((evidence/'candidate-browser.json').read_text());assert proof['passed']and len(proof['profiles'])==4
     cycles.append(dict(image=image,image_id=docker('image','inspect',image,'--format','{{.Id}}'),commit=expected,health=True,anonymous_api=401))
   finally:
    exists=subprocess.run(['docker','inspect',name],capture_output=True,text=True,timeout=15).returncode==0
    if exists:
     try:
      logs=subprocess.run(['docker','logs',name],capture_output=True,text=True,timeout=20);(root/(name+'.log')).write_text(logs.stdout+logs.stderr)
     finally:docker('rm','--force',name)
  after=await fingerprint();assert set(before)==set(after);changed={t for t in before if before[t]!=after[t]}
  assert changed<={'hmu_monitoring_sources','hmu_usage_events','timbangan_akun','kantor_heartbeat'},changed
  (root/'shell-image-recovery.json').write_text(json.dumps(dict(passed=True,cycles=cycles,rollback='v141 source rebuild; official Railway rollback deployment is separate',business_unchanged=True,metadata_tables_changed=sorted(changed),production=False),indent=2)+'\n')
 finally:path.unlink(missing_ok=True)
