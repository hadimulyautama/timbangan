"""Create two fresh, owned loopback uji_rust_* DBs; never accept remote data."""
import asyncio,json,os,secrets,uuid
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
import asyncpg
async def main():
 root=Path(os.environ['UJI_RUST_OUT']).resolve();root.mkdir(parents=True,exist_ok=True)
 (root/'private').mkdir(mode=0o700,exist_ok=True);(root/'evidence').mkdir(exist_ok=True)
 path=root/'private/fixture.json';assert not path.exists(),'Fixture exists; read receipt before retry'
 u=urlsplit(os.environ['UJI_RUST_ADMIN_URL'])
 assert u.scheme=='postgresql+asyncpg' and u.hostname=='127.0.0.1' and u.path.startswith('/uji_') and not u.query
 assert u.username=='fixture' and u.password and u.port
 c=await asyncpg.connect(os.environ['UJI_RUST_ADMIN_URL'].replace('postgresql+asyncpg://','postgresql://'))
 try:
  config=dict(owner='rust-riwayat-'+uuid.uuid4().hex,port=u.port,password=u.password,tenants={})
  for i,key in enumerate(('tf_a','tf_b'),31):
   name='uji_rust_'+key
   assert not await c.fetchval('SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname=$1)',name),'DB already exists; inspect owner'
   await c.execute('CREATE DATABASE '+name)
   config['tenants'][key]=dict(company=i,room=f'00000000-0000-4000-8000-{i:012}',secret=secrets.token_hex(32),url=urlunsplit((u.scheme,u.netloc,'/'+name,'','')))
  path.write_text(json.dumps(config));path.chmod(0o600)
  (root/'evidence/fixture.json').write_text(json.dumps(dict(owner=config['owner'],port=u.port,databases=list(config['tenants']),production=False)))
 finally:await c.close()
asyncio.run(main())
