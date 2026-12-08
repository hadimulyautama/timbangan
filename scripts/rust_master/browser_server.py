"""Halaman asli pada fixture; tidak menghubungkan perangkat atau menerima Simpan."""
import asyncio,json,socket,os
import common_master as C
import uvicorn
from starlette.requests import Request
from starlette.responses import Response
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 state={'writes':[],'pages':[]}
 async def local(scope,receive,send):
  if scope['type']=='http':
   r=Request(scope)
   if r.url.hostname!='127.0.0.1':return await Response(status_code=403)(scope,receive,send)
   if r.url.path=='/__fixture/stop':server.should_exit=True;return await Response(status_code=204)(scope,receive,send)
   if r.url.path=='/__fixture/native':os.environ['TERAFLOW_RUST_MASTER']='0';return await Response(status_code=204)(scope,receive,send)
   if r.url.path=='/__fixture/rust':os.environ['TERAFLOW_RUST_MASTER']='1';return await Response(status_code=204)(scope,receive,send)
   if r.method=='POST' and r.url.path=='/timbangan/monitoring/aktivitas':return await Response(status_code=202)(scope,receive,send)
   if r.method not in ('GET','HEAD'):state['writes'].append(r.url.path);return await Response(status_code=405)(scope,receive,send)
   # Status perangkat offline eksplisit. Tidak menyentuh jembatan timbang nyata.
   if r.url.path=='/timbangan/aliran':return await Response(status_code=503)(scope,receive,send)
   if r.url.path in C.PATHS:state['pages'].append(r.url.path)
  return await C.app(scope,receive,send)
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(64);sock.setblocking(False)
 account=next(a for a,_ in pairs if a.role=='PETUGAS')
 data=dict(origin='http://127.0.0.1:'+str(sock.getsockname()[1]),cookie_name=C.security.NAMA_COOKIE,cookie=C.security.buat_token(account.id),role=account.role)
 path=C.ROOT/'private/browser.json';path.write_text(json.dumps(data));path.chmod(0o600)
 server=uvicorn.Server(uvicorn.Config(local,log_level='error',lifespan='off',timeout_graceful_shutdown=3))
 try:await server.serve(sockets=[sock])
 finally:
  assert not state['writes'];assert before==await C.snapshot()
  C.receipt('master-browser-server.json',dict(**state,business_unchanged=True,physical_device_used=False));sock.close();await C.close(pairs)
asyncio.run(main())
