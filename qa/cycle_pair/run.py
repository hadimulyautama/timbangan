"""Official runner only; one owned DB, two UI widths, local images, no full CI."""
import asyncio,json,os,subprocess,sys,signal,shutil
from pathlib import Path
import asyncpg
ROOT=Path(os.environ['GITHUB_WORKSPACE']);TF=ROOT/'tf';PF=ROOT/'pf';HARNESS=Path(__file__).parent;OUT=ROOT/'cycle-evidence';OUT.mkdir(exist_ok=True)
pins=json.loads((HARNESS/'pins.json').read_text())
for name,path in [('teraflow',TF),('padiflow',PF)]:
 def g(*args):return subprocess.check_output(['git',*args],cwd=path,text=True).strip()
 assert g('rev-parse','HEAD')==pins[name]['public'];assert g('rev-parse','HEAD^{tree}')==pins[name]['tree']
 assert g('rev-parse','HEAD^')==pins[name]['parent']
 assert not(path/'.env').exists()
name='uji_tf_pair_gate_owned'
async def db(command):
 c=await asyncpg.connect(host='127.0.0.1',user='fixture',password='synthetic-only',database='postgres')
 try:return await c.execute(command)
 finally:await c.close()
assert os.environ.get('GITHUB_ACTIONS')=='true'
asyncio.run(db('CREATE DATABASE '+name))
# PF pytest fixture uses a fresh engine without app connect_args. Match the
# real app's session timezone so opaque timestamp frames are comparable.
asyncio.run(db("ALTER DATABASE "+name+" SET timezone TO 'Asia/Jakarta'"))
env={k:v for k,v in os.environ.items()if k in('PATH','HOME','LANG','LD_LIBRARY_PATH')}
url=f'postgresql+asyncpg://fixture:synthetic-only@127.0.0.1:5432/{name}'
pfpy=PF/'.venv/bin/python';tfpy=TF/'.venv/bin/python'
env.update(DATABASE_URL=url,UJI_PG_URL=url,SECRET_KEY='synthetic-ticket-age-only',APP_TIMEZONE='Asia/Jakarta',HMU_COMPANY_ID='141',HMU_RUANG_DATA='00000000-0000-4000-8000-000000000141',PERAN_PROSES='web',TF_PAIR_ROOT=str(TF),PF_PAIR_ROOT=str(PF),TF_PAIR_PY=str(tfpy),PADIFLOW_SIKLUS_OPERATOR_V2='1',PAIR_OUT=str(OUT))
(TF/'evidence/pair').mkdir(parents=True,exist_ok=True)
cleanup={};result=1
try:
 phases=[(PF,pfpy,['-m','alembic','upgrade','0063_sebab_selisih_timbang']),(TF,tfpy,['-m','alembic','stamp','0026_timbangan_hapus_pengawas']),(TF,tfpy,['-m','alembic','upgrade','0038_kunci_baris_64']),(PF,pfpy,['-m','alembic','upgrade','head']),(TF,tfpy,['-m','alembic','upgrade','head'])]
 with(OUT/'schema.log').open('wb')as log:
  for cwd,py,args in phases:subprocess.run([str(py),*args],cwd=cwd,env={**env,'PYTHONPATH':str(cwd)},stdout=log,stderr=log,check=True,timeout=180)
 env['PYTHONPATH']=str(HARNESS)+os.pathsep+str(PF)
 q=subprocess.run([str(pfpy),'-m','pytest','-p','tests.pg.conftest','-p','cycle_authority_fixture_plugin','-q','-o','addopts=','--tb=short',str(HARNESS/'test_ui.py'),'--junitxml='+str(OUT/'result.xml')],cwd=PF,env=env,capture_output=True,text=True,timeout=1200)
 (OUT/'result.log').write_text(q.stdout+q.stderr);print((q.stdout+q.stderr)[-10000:],flush=True);result=q.returncode
 if result==0:
  # Only build after both real UI paths pass. These are unmodified Dockerfiles.
  for app,path,tag in [('teraflow',TF,'cycle-tf:exact'),('padiflow',PF,'cycle-pf:exact')]:
   with(OUT/(app+'-build.log')).open('wb')as log:
    subprocess.run(['docker','buildx','build','--load','--provenance=false','--metadata-file',str(OUT/(app+'-build.json')),'--tag',tag,'--build-arg','RAILWAY_GIT_COMMIT_SHA='+pins[app]['public'],str(path)],stdout=log,stderr=log,check=True,timeout=3600)
  (OUT/'images.json').write_bytes(subprocess.check_output(['docker','image','inspect','cycle-tf:exact','cycle-pf:exact']))
  probe_env={**env,'PYTHONPATH':'/app','PADIFLOW_SIKLUS_OPERATOR_V2':'0','TERAFLOW_SIKLUS_PENGIRIMAN_V2':'0','TIMBANGAN_SECRET_KEY':'synthetic-pair-native-only','INTERNAL_API_TOKEN':'synthetic-cycle-authority','PRODUKSI_API_URL':'http://127.0.0.1:46147','PRODUKSI_API_TOKEN':'synthetic-cycle-authority','PAIR_IMAGE_ARGS':(OUT/'image-input.json').read_text()}
  allowed=['DATABASE_URL','HMU_COMPANY_ID','HMU_RUANG_DATA','SECRET_KEY','APP_TIMEZONE','PYTHONPATH','PADIFLOW_SIKLUS_OPERATOR_V2','TERAFLOW_SIKLUS_PENGIRIMAN_V2','TIMBANGAN_SECRET_KEY','INTERNAL_API_TOKEN','PRODUKSI_API_URL','PRODUKSI_API_TOKEN','PAIR_IMAGE_ARGS','PERAN_PROSES']
  common=['docker','run','--rm','--network','host']
  for k in allowed:common+=['--env',k+'='+probe_env[k]]
  # Real PadiFlow image ENTRYPOINT + HTTP, with unrelated workers disabled.
  subprocess.run([*common,'--detach','--name','cycle-owned-peer-runtime','cycle-pf:exact','uvicorn','app.main:app','--host','127.0.0.1','--port','46147','--lifespan','off'],check=True,capture_output=True)
  import time,httpx
  for attempt in range(120):
   try:
    if httpx.get('http://127.0.0.1:46147/health',timeout=2,trust_env=False).status_code==200:break
   except httpx.HTTPError:pass
   time.sleep(.5)
  else:raise RuntimeError('Owned PadiFlow image readiness timeout')
  async def fingerprint():
   c=await asyncpg.connect(host='127.0.0.1',user='fixture',password='synthetic-only',database=name)
   try:
    row=await c.fetchval('SELECT to_jsonb(t)::text FROM timbangan_transaksi t WHERE id=$1',json.loads(probe_env['PAIR_IMAGE_ARGS'])['tid'])
    counts=await c.fetchrow("SELECT (SELECT count(*) FROM timbangan_transaksi) tickets,(SELECT count(*) FROM timbangan_audit WHERE aksi='KOREKSI') audits")
    return row,dict(counts)
   finally:await c.close()
  before=asyncio.run(fingerprint());assert before[1]==dict(tickets=1,audits=1)
  for app,image in [('padiflow','cycle-pf:exact'),('teraflow','cycle-tf:exact')]:
   with(OUT/(app+'-image-probe.log')).open('wb')as log:
    subprocess.run([*common,'--env','PAIR_IMAGE_APP='+app,'--volume',str(HARNESS/'image_probe.py')+':/probe.py:ro','--name','cycle-owned-1280-'+app,image,'python','/probe.py'],stdout=log,stderr=log,check=True,timeout=180)
   assert 'IMAGE_PROBE_PASS'in(OUT/(app+'-image-probe.log')).read_text()
  assert asyncio.run(fingerprint())==before
  (OUT/'image-receipt.json').write_text(json.dumps(dict(outcome='PASS',flag_off=True,source=pins,ticket_invariant=True,tickets=1,audits=1,heads=['0136_siklus_timbang','0052_siklus_pengiriman'],background_workers_started=False))+'\n')
finally:
 for app in('padiflow','teraflow'):
  for width in(390,1280):
   container=f'cycle-owned-{width}-{app}'
   if subprocess.run(['docker','container','inspect',container],capture_output=True).returncode==0:subprocess.run(['docker','rm','--force',container],capture_output=True,check=True)
   assert subprocess.run(['docker','container','inspect',container],capture_output=True).returncode!=0
 peer_name='cycle-owned-peer-runtime'
 if subprocess.run(['docker','container','inspect',peer_name],capture_output=True).returncode==0:subprocess.run(['docker','rm','--force',peer_name],capture_output=True,check=True)
 assert subprocess.run(['docker','container','inspect',peer_name],capture_output=True).returncode!=0
 cleanup['owned_image_containers_absent']=True
 asyncio.run(db('DROP DATABASE '+name+' WITH (FORCE)'));cleanup['owned_database_dropped']=True
 control=TF/'evidence/pair/control'
 if control.exists():
  pidfile=control/'native.pid'
  if pidfile.exists():
   pid=int(pidfile.read_text());cmd=Path(f'/proc/{pid}/cmdline')
   if cmd.exists() and 'native_server.py' in cmd.read_bytes().decode().replace('\0',' '):os.kill(pid,signal.SIGTERM)
  shutil.rmtree(control)
 cleanup['native_control_removed']=not control.exists()
 # Fixture support closes both app processes in finally; no cookies/control/logs uploaded.
 (OUT/'cleanup.json').write_text(json.dumps(cleanup)+'\n')
 (OUT/'pins.json').write_text(json.dumps(pins,indent=2)+'\n')
print('PAIR_GATE_OUTCOME',result,cleanup,flush=True)
sys.exit(result)
