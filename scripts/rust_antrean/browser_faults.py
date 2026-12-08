"""Loopback-only fault controls, never included in the production image.

Faults originate at the fixture server so service-worker/interception and
background pagination cannot consume a failure intended for another query.
"""
import asyncio
from starlette.responses import JSONResponse, Response

API='/timbangan/api/v1/antrean/partai'
QUERY='retry-fixture-no-result'

class Faults:
 def __init__(self,hold_timeout=10):
  self.fail_left=0;self.target=None;self.gate=None;self.arrivals=0
  self.failures=[];self.holds=[];self.hold_timeout=hold_timeout
 def summary(self):
  return dict(failures=self.failures,holds=self.holds,active_hold=self.target is not None,arrivals=self.arrivals,fail_left=self.fail_left)
 async def handle(self,r):
  if r.method!='GET':return None
  if r.url.path=='/__fixture/fail-next':
   self.fail_left=1;return Response(status_code=204)
  if r.url.path=='/__fixture/hold':
   page=r.query_params.get('halaman')
   if page not in ('1','2') or self.target is not None:return Response(status_code=409)
   self.target=('',page);self.gate=asyncio.Event();self.arrivals=0
   return Response(status_code=204)
  if r.url.path=='/__fixture/release':
   self.target=None
   if self.gate:self.gate.set()
   return Response(status_code=204)
  if r.url.path=='/__fixture/status':return JSONResponse(self.summary())
  if r.url.path!=API:return None
  key=(r.query_params.get('q',''),r.query_params.get('halaman','1'))
  if key==(QUERY,'1') and self.fail_left:
   self.fail_left-=1;self.failures.append(dict(q=key[0],halaman=key[1]))
   return JSONResponse({'message':'Gagal baca sintetis'},status_code=503)
  if self.target==key:
   gate=self.gate;self.arrivals+=1;self.holds.append(dict(halaman=key[1]))
   try:await asyncio.wait_for(gate.wait(),self.hold_timeout)
   except asyncio.TimeoutError:
    self.target=None;gate.set()
    return JSONResponse({'message':'Fixture hold timed out'},status_code=503)
  return None
