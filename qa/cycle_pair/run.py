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
finally:
 for app in('padiflow','teraflow'):
  for width in(390,1280):
   container=f'cycle-owned-{width}-{app}'
   if subprocess.run(['docker','container','inspect',container],capture_output=True).returncode==0:subprocess.run(['docker','rm','--force',container],capture_output=True,check=True)
   assert subprocess.run(['docker','container','inspect',container],capture_output=True).returncode!=0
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
