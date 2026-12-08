"""Own loopback browser app; no business POSTs or real scale transport."""
import asyncio,json,socket,os
import common_antrean as C
from browser_faults import Faults
import uvicorn
from starlette.requests import Request
from starlette.responses import Response
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 state={'writes':[]};server=None;faults=Faults()
 async def local(scope,receive,send):
  if scope['type']=='http':
   r=Request(scope)
   if r.url.hostname!='127.0.0.1':return await Response(status_code=403)(scope,receive,send)
   if r.url.path=='/__fixture/stop':server.should_exit=True;return await Response(status_code=204)(scope,receive,send)
   if r.url.path=='/__fixture/native':os.environ['TERAFLOW_RUST_ANTREAN']='0';return await Response(status_code=204)(scope,receive,send)
   if r.url.path=='/__fixture/rust':os.environ['TERAFLOW_RUST_ANTREAN']='1';return await Response(status_code=204)(scope,receive,send)
   if r.method=='POST' and r.url.path=='/timbangan/monitoring/aktivitas':return await Response(status_code=202)(scope,receive,send)
   if r.method not in ('GET','HEAD'):state['writes'].append(r.url.path);return await Response(status_code=405)(scope,receive,send)
   if r.url.path=='/timbangan/aliran':return await Response(status_code=503)(scope,receive,send)
   injected=await faults.handle(r)
   if injected is not None:return await injected(scope,receive,send)
  return await C.app(scope,receive,send)
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(64);sock.setblocking(False)
 actor=next(a for a,_ in pairs if a.role=='PETUGAS')
 cfg=dict(origin='http://127.0.0.1:'+str(sock.getsockname()[1]),cookie_name=C.security.NAMA_COOKIE,cookie=C.security.buat_token(actor.id),role=actor.role)
 path=C.ROOT/'private/browser.json';path.write_text(json.dumps(cfg));path.chmod(0o600)
 server=uvicorn.Server(uvicorn.Config(local,log_level='error',lifespan='off',timeout_graceful_shutdown=3))
 try:await server.serve(sockets=[sock])
 finally:
  assert not state['writes'];assert before==await C.snapshot();C.receipt('antrean-browser-server.json',dict(**state,business_unchanged=True,physical_device=False,fault_controls=faults.summary()));sock.close();await C.close(pairs)
asyncio.run(main())
