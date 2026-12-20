"""Disposable loopback PostgreSQL only. Each child owns one company DB."""
import os,sys,uuid,asyncio,json,subprocess
from pathlib import Path
import asyncpg
ROOT=Path(__file__).resolve().parents[2];owner=uuid.uuid4().hex
entry=os.environ.get('UJI_SAVE_ENTRY','entry.py');assert entry in ('entry.py','draft_entry.py','jasa_draft_entry.py','jasa_finish_entry.py','bebas_draft_entry.py','bebas_finish_entry.py','bebas_once_entry.py','partai_append_entry.py','partai_finish_entry.py','partai_add_finish_entry.py','partai_create_entry.py','partai_variants_entry.py','partai_multi_entry.py','partai_direct_finish_entry.py','partai_external_entry.py','partai_batch_continue_entry.py','first_incoming_entry.py','first_external_entry.py','transfer_entry.py','first_jasa_entry.py','bebas_two_first_entry.py','new_vehicle_entry.py','driver_identity_entry.py','once_identity_entry.py','transfer_identity_entry.py','return_incoming_entry.py','return_outgoing_entry.py','native_plain_entry.py','regular_plain_entry.py','external_plain_entry.py','external_plain_rust_entry.py','external_queue_identity_entry.py','bebas_plain_entry.py','mandiri_plain_entry.py','return_plain_entry.py','partai_plain_entry.py','transfer_second_ui_entry.py','return_second_ui_entry.py','supplier_effective_entry.py')
out=Path(os.environ.get('UJI_SAVE_OUT',str(ROOT/'evidence/save'))).resolve();out.mkdir(parents=True,exist_ok=True)
async def bootstrap(env,key):
 source=Path(os.environ.get('UJI_PF_SOURCE',str(ROOT/'tools/padiflow-schema'))).resolve()
 jobs=[('pf',['upgrade','0063_sebab_selisih_timbang']),('tf',['stamp','0026_timbangan_hapus_pengawas']),('tf',['upgrade','0038_kunci_baris_64']),('pf',['upgrade','head']),('tf',['upgrade','head'])]
 for n,(which,args) in enumerate(jobs):
  cwd=source if which=='pf'else ROOT
  proc=await asyncio.create_subprocess_exec(sys.executable,'-m','alembic',*args,cwd=cwd,env={**env,'PYTHONPATH':str(cwd)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
  output,_=await proc.communicate();(out/f'schema-{key}-{n}.log').write_bytes(output);assert proc.returncode==0,f'schema-{key}-{n}.log'
 c=await asyncpg.connect(env['DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://'))
 try:
  names=await c.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename NOT LIKE 'alembic_version%'")
  assert all(x['tablename'].replace('_','').isalnum()for x in names)
  await c.execute('TRUNCATE '+','.join('"'+x['tablename']+'"'for x in names)+' RESTART IDENTITY CASCADE')
  versions={t:await c.fetchval('SELECT version_num FROM '+t)for t in ['alembic_version','alembic_version_timbangan']}
 finally:await c.close()
 sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()
 (out/f'schema-{key}.json').write_text(json.dumps(dict(canonical_order=True,padiflow_source=sha,versions=versions,production=False),indent=2))
async def main():
 c=await asyncpg.connect('postgresql://fixture@127.0.0.1:55439/uji_save');owned=[]
 try:
  for company in map(int,os.getenv('UJI_SAVE_COMPANIES','41,42').split(',')):
   assert company in (41,42)
   name=f'uji_save_{owner}_{company}';await c.execute("CREATE DATABASE "+name+" ENCODING 'UTF8' TEMPLATE template0");owned.append(name)
   env={**os.environ,'DATABASE_URL':f'postgresql+asyncpg://fixture@127.0.0.1:55439/{name}','HMU_COMPANY_ID':str(company),'HMU_RUANG_DATA':f'00000000-0000-4000-8000-{company:012}','HMU_SESI_LAMA_SAMPAI':'0','SECRET_KEY':'synthetic-only-01234567890123456789','TIMBANGAN_SECRET_KEY':'synthetic-only-01234567890123456789','TERAFLOW_RUST_BIN':os.environ.get('UJI_SAVE_BINARY',str(ROOT/'backend/target/release/teraflow-riwayat-reader')),'APP_TIMEZONE':'Asia/Jakarta','PRODUKSI_API_URL':'','PRODUKSI_WEB_URL':'','INTERNAL_API_TOKEN':'synthetic-only','TERAFLOW_REACT_TIMBANG_KEDUA':'1','TERAFLOW_RUST_SIMPAN_KEDUA':'1','CANONICAL_SAVE_SCHEMA':'1','PLAYWRIGHT_BROWSERS_PATH':str(ROOT/'tools/browsers'),'SAVE_OUT':str(out),'PYTHONPATH':str(ROOT)}
   await bootstrap(env,company)
   with (out/f'entry-{company}.log').open('w') as log:
    proc=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save'/entry),env=env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    code=await proc.wait()
   assert code==0,f'entry-{company}.log (exit {code})'
 finally:
  for name in reversed(owned):await c.execute('DROP DATABASE '+name+' WITH (FORCE)')
  await c.close();(out/'cleanup.json').write_text(json.dumps(dict(owner=owner,owned_databases_dropped=owned,production=False),indent=2))
asyncio.run(main())
