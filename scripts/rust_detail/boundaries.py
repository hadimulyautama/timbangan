import asyncio,base64,json,time,hmac,hashlib
import common_detail as C
from sqlalchemy import text
async def main():
 C.protect();pairs=await C.clients();await C.reader.mulai();assert C.reader._PROSES
 ids=json.loads((C.ROOT/'evidence'/f'{C.tenant}-detail-seed.json').read_text())['ids'];c=pairs[0][1]
 path='/api/v1/detail';proof=dict(company_id=C.cfg['company'],ruang_id=C.cfg['room'],actor=pairs[0][0].id,role=pairs[0][0].role,exp=int(time.time())+2,path=C.API,contract=1,params={'id':ids['open']})
 def headers(p,sign=True):
  e=base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=');s=base64.urlsafe_b64encode(hmac.new(C.reader._KUNCI,e.encode(),hashlib.sha256).digest()).decode().rstrip('=')
  return {'x-riwayat-proof':e,'x-riwayat-signature':s if sign else 'wrong'}
 try:
  # Use canonical claims, not a fabricated business session. Private fixture
  # proof variants below are negative tests against the actual signed reader.
  from hmu_identitas.ruang_data import KUNCI
  assert (await C.reader._KLIEN.get(path)).status_code==403
  for change in ({'company_id':99999},{'ruang_id':'wrong'},{'path':'/wrong'},{'exp':int(time.time())-5},{'role':'viewer'},{'actor':0}):
   r=await C.reader._KLIEN.get(path,headers=headers({**proof,**change}));assert r.status_code in (403,422),r.status_code
  assert (await C.reader._KLIEN.get(path,headers=headers(proof,False))).status_code==403
  # Gateway always validates a fresh real synthetic login before Rust.
  C.security.NAMA_COOKIE
  token=c.cookies.get(C.security.NAMA_COOKIE);c.cookies.clear();assert (await c.get(C.API,params={'id':ids['open']})).status_code==401;c.cookies.set(C.security.NAMA_COOKIE,token)
  async with C.Session() as db:
   original=await db.scalar(text('SELECT status FROM timbangan_akun WHERE id=:id'),dict(id=pairs[0][0].id))
   await db.execute(text("UPDATE timbangan_akun SET status='nonaktif' WHERE id=:id"),dict(id=pairs[0][0].id));await db.commit()
  try:assert (await c.get(C.API,params={'id':ids['open']})).status_code==401
  finally:
   async with C.Session() as db:await db.execute(text('UPDATE timbangan_akun SET status=:s WHERE id=:id'),dict(s=original,id=pairs[0][0].id));await db.commit()
  assert (await c.get(C.API,params={'id':ids['open']})).headers['x-teraflow-detail-reader']=='laravel-rust'
  C.receipt(C.tenant+'-detail-boundaries.json',dict(unsigned=1,invalid_proof=7,anonymous=1,revoked=1,recovered=1))
 finally:await C.close(pairs)
asyncio.run(main())
