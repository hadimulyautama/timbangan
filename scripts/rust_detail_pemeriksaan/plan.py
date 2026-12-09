"""Untimed EXPLAIN ANALYZE on the owned small synthetic PostgreSQL only."""
import asyncio,json,asyncpg
from pathlib import Path
import common_detail as C
async def main():
 C.protect();ident=json.loads((C.ROOT/'evidence'/f'{C.tenant}-pemeriksaan-seed.json').read_text())['ids']['closed'];sql=(C.SOURCE/'backend/src/persistence/dao/detail_v3.sql').read_text()
 db=await asyncpg.connect(C.cfg['url'].replace('postgresql+asyncpg://','postgresql://'),server_settings={'default_transaction_read_only':'on','statement_timeout':'5000'})
 try:
  async with db.transaction(readonly=True):
   rows=await db.fetch('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+sql,ident,True)
   C.receipt('pemeriksaan-plan.json',dict(plan=json.loads(rows[0][0]),fixture_only=True,limits='One selected ticket; SQL gateway counts are observed separately; total Rust statement count not measured.'))
 finally:await db.close();await C.close()
asyncio.run(main())
