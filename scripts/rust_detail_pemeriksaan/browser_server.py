"""Synthetic loopback browser backend; real PG/Rust, GET-only, no device IO."""
import asyncio,json,socket,os
import common_detail as C
import uvicorn
from starlette.requests import Request
from starlette.responses import Response,JSONResponse
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 state={'writes':[],'fail':0,'delay':0,'failed':0,'delayed':0};server=None
 async def local(scope,receive,send):
  if scope['type']=='http':
   r=Request(scope)
   if r.url.hostname!='127.0.0.1':return await Response(status_code=403)(scope,receive,send)
   if r.url.path=='/__fixture/stop':server.should_exit=True;return await Response(status_code=204)(scope,receive,send)
   if r.url.path=='/__fixture/fail':state['fail']=1;return await Response(status_code=204)(scope,receive,send)
   if r.url.path=='/__fixture/delay':state['delay']=1;return await Response(status_code=204)(scope,receive,send)
   if r.method=='POST' and r.url.path=='/timbangan/monitoring/aktivitas':return await Response(status_code=202)(scope,receive,send)
   if r.method not in ('GET','HEAD'):state['writes'].append(r.url.path);return await Response(status_code=405)(scope,receive,send)
   if r.url.path=='/timbangan/aliran':return await Response(status_code=503)(scope,receive,send)
   if r.url.path in (C.API,'/timbangan/api/v3/detail'):
    if state['fail']:
     state['fail']=0;state['failed']+=1;return await JSONResponse({'code':'READ_UNAVAILABLE','message':'Jaringan fixture terputus'},status_code=503)(scope,receive,send)
    if state['delay']:state['delay']=0;state['delayed']+=1;await asyncio.sleep(.8)
  return await C.app(scope,receive,send)
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(64);sock.setblocking(False)
 actor=next(a for a,_ in pairs if a.role=='PETUGAS');ids=json.loads((C.ROOT/'evidence'/f'{C.tenant}-pemeriksaan-seed.json').read_text())['ids']
 cfg=dict(origin='http://127.0.0.1:'+str(sock.getsockname()[1]),cookie_name=C.security.NAMA_COOKIE,cookie=C.security.buat_token(actor.id),role=actor.role,ids=ids,admin_cookie=C.security.buat_token(next(a for a,_ in pairs if a.role=='ADMIN').id))
 path=C.ROOT/'private/pemeriksaan-browser.json';path.write_text(json.dumps(cfg));path.chmod(0o600)
 server=uvicorn.Server(uvicorn.Config(local,log_level='error',lifespan='off',timeout_graceful_shutdown=3))
 try:await server.serve(sockets=[sock])
 finally:
  assert not state['writes'];assert before==await C.snapshot();C.receipt('pemeriksaan-browser-server.json',dict(**state,business_unchanged=True,physical_device=False));sock.close();await C.close(pairs)
asyncio.run(main())
