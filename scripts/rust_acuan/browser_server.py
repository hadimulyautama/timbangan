"""Owned loopback native browser entry, no real hardware or background writers."""
import asyncio,json,socket
import common as C
import uvicorn
from starlette.requests import Request
from starlette.responses import Response
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 state={'fail':False,'pages':[],'writes':[]}
 async def local(scope,receive,send):
  if scope['type']=='http':
   r=Request(scope)
   if r.url.hostname!='127.0.0.1':return await Response(status_code=403)(scope,receive,send)
   if r.url.path=='/__fixture/stop':server.should_exit=True;return await Response(status_code=204)(scope,receive,send)
   if r.url.path=='/__fixture/fail':state['fail']=True;return await Response(status_code=204)(scope,receive,send)
   if r.method=='POST' and r.url.path=='/timbangan/monitoring/aktivitas':return await Response(status_code=202)(scope,receive,send)
   if r.method not in ('GET','HEAD'):state['writes'].append(r.url.path);return await Response(status_code=405)(scope,receive,send)
   if r.url.path=='/timbangan/aliran':return await Response(status_code=503)(scope,receive,send)
   if r.url.path=='/timbangan/transaksi':
    state['pages'].append(r.url.query)
    if state['fail'] and r.query_params.get('hal')=='2':state['fail']=False;return await Response(status_code=503)(scope,receive,send)
  return await C.app(scope,receive,send)
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(64);sock.setblocking(False)
 origin='http://127.0.0.1:'+str(sock.getsockname()[1])
 data=dict(origin=origin,cookie_name=C.security.NAMA_COOKIE,cookie=C.security.buat_token(pairs[2][0].id))
 private=C.ROOT/'private/browser.json';private.write_text(json.dumps(data));private.chmod(0o600)
 server=uvicorn.Server(uvicorn.Config(local,log_level='error',lifespan='off',timeout_graceful_shutdown=3))
 try:await server.serve(sockets=[sock])
 finally:
  assert not state['writes'];assert before==await C.snapshot()
  (C.ROOT/'evidence/browser-server.json').write_text(json.dumps(dict(state=state,business_unchanged=True),indent=2))
  sock.close();await C.close(pairs)
asyncio.run(main())
