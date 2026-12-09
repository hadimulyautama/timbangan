"""Owned synthetic loopback PostgreSQL only; two tenants, bounded, always cleanup."""
import asyncio,json,os,signal,socket,subprocess,sys,uuid,shutil
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
import asyncpg
SOURCE=Path(__file__).resolve().parents[2];SCRIPTS=Path(__file__).resolve().parent
ROOT=Path(os.environ['UJI_SHIP_OUT']).resolve();ROOT.mkdir(parents=True,exist_ok=True)
OWNER=uuid.uuid4().hex;PRIVATE=ROOT/('private-'+OWNER);PRIVATE.mkdir(mode=0o700);(PRIVATE/'owner').write_text(OWNER)
ADMIN=os.environ['UJI_SHIP_ADMIN_URL'];U=urlsplit(ADMIN)
assert U.scheme=='postgresql+asyncpg' and U.hostname=='127.0.0.1' and U.port and U.username=='fixture' and U.path.startswith('/uji_') and not U.query
assert Path(os.environ['UJI_SHIP_BINARY']).is_file() and Path(os.environ['PF_FIXTURE_BINARY']).is_file()
async def database(action,name):
 assert name.startswith('uji_ship_'+OWNER+'_') and name.replace('_','').isalnum()
 db=await asyncpg.connect(ADMIN.replace('postgresql+asyncpg://','postgresql://'))
 try:
  if action=='create':
   assert not await db.fetchval('SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname=$1)',name)
   await db.execute('CREATE DATABASE '+name)
  else:
   await db.execute('DROP DATABASE '+name+' WITH (FORCE)')
 finally:await db.close()
def bootstrap(env,key):
 jobs=[('pf',['upgrade','0063_sebab_selisih_timbang']),('tf',['stamp','0026_timbangan_hapus_pengawas']),('tf',['upgrade','0038_kunci_baris_64']),('pf',['upgrade','head']),('tf',['upgrade','head'])]
 for n,(app,args) in enumerate(jobs):
  py=os.environ['UJI_PF_PYTHON'] if app=='pf' else sys.executable;source=Path(os.environ['UJI_PF_SOURCE']) if app=='pf' else SOURCE
  result=subprocess.run([py,'-m','alembic',*args],cwd=source,env=env,capture_output=True,text=True,timeout=180)
  (ROOT/f'bootstrap-{key}-{n}.log').write_text(result.stdout+result.stderr);assert result.returncode==0,'See owned bootstrap log'
async def truncate(url):
 db=await asyncpg.connect(url.replace('postgresql+asyncpg://','postgresql://'))
 try:
  tables=await db.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename NOT LIKE 'alembic_version%'")
  assert all(t['tablename'].replace('_','').isalnum() for t in tables)
  await db.execute('TRUNCATE '+','.join('"'+t['tablename']+'"' for t in tables)+' RESTART IDENTITY CASCADE')
 finally:await db.close()
created=[];clean=[]
try:
 for company,key in [(41,'a'),(42,'b')]:
  name='uji_ship_'+OWNER+'_'+key;asyncio.run(database('create',name));created.append(name)
  url=urlunsplit((U.scheme,U.netloc,'/'+name,'',''))
  with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
  env={**os.environ,'DATABASE_URL':url,'HMU_COMPANY_ID':str(company),'HMU_RUANG_DATA':f'00000000-0000-4000-8000-{company:012}','HMU_SESI_LAMA_SAMPAI':'0','SECRET_KEY':'fixture-only-key-01234567890123456789','TIMBANGAN_SECRET_KEY':'fixture-only-key-01234567890123456789','PRODUKSI_API_URL':f'http://127.0.0.1:{port}','PRODUKSI_WEB_URL':f'http://127.0.0.1:{port}','INTERNAL_API_TOKEN':'fixture-service-only','PRODUKSI_API_TOKEN':'fixture-service-only','PADIFLOW_RUST_PENGIRIMAN_STATUS':'1','TERAFLOW_RUST_BIN':os.environ['UJI_SHIP_BINARY'],'FIXTURE_PROVIDER_PYTHON':os.environ['UJI_PF_PYTHON'],'FIXTURE_PROVIDER_PORT':str(port),'FIXTURE_PRIVATE':str(PRIVATE),'FIXTURE_COMPANY':str(company),'APP_TIMEZONE':'Asia/Jakarta','KLEDO_API_KEY':'','CONSOLE_WEBSITE_URL':'','HMU_MONITORING_ENABLED':'0','UJI_SHIP_CANONICAL':'1'}
  bootstrap(env,key);asyncio.run(truncate(url))
  with (ROOT/f'entry-{company}.log').open('w') as log:
   child=subprocess.Popen([sys.executable,str(SCRIPTS/'entry.py')],cwd=SOURCE,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
   try:code=child.wait(timeout=300)
   finally:
    try:os.killpg(child.pid,signal.SIGTERM)
    except ProcessLookupError:pass
    if child.poll() is None:child.wait(timeout=10)
  assert code==0,f'See entry-{company}.log'
finally:
 for name in reversed(created):asyncio.run(database('drop',name));clean.append(name)
 assert (PRIVATE/'owner').read_text()==OWNER;shutil.rmtree(PRIVATE)
 (ROOT/'cleanup.json').write_text(json.dumps({'owner':OWNER,'owned_databases_dropped':clean,'private_removed':True,'production':False},indent=2))
