"""Only delete fixture-owned loopback databases listed in our receipt."""
import asyncio,json,os
from pathlib import Path
from urllib.parse import urlsplit
import asyncpg
async def main():
 root=Path(os.environ['UJI_RUST_OUT']);path=root/'private/fixture.json'
 if not path.exists():return
 f=json.loads(path.read_text());u=urlsplit(os.environ['UJI_RUST_ADMIN_URL']);assert u.hostname=='127.0.0.1' and u.port==f['port'] and u.username=='fixture' and u.path.startswith('/uji_')
 c=await asyncpg.connect(os.environ['UJI_RUST_ADMIN_URL'].replace('postgresql+asyncpg://','postgresql://'))
 try:
  for name,t in f['tenants'].items():
   v=urlsplit(t['url']);db='uji_rust_'+name
   assert name in ('tf_a','tf_b') and v.hostname==u.hostname and v.port==u.port and v.path=='/'+db
   await c.execute('DROP DATABASE IF EXISTS '+db+' WITH (FORCE)')
  (root/'evidence/cleanup.json').write_text(json.dumps(dict(owner=f['owner'],removed=list(f['tenants']),production=False)))
 finally:await c.close()
asyncio.run(main())
