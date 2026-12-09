"""Minimal shim on owned loopback: actual provider auth and Rust, no product edits."""
import os,sys,asyncio,socket,base64,secrets
from pathlib import Path
from contextlib import asynccontextmanager
SOURCE=Path(os.environ['UJI_PF_SOURCE']).resolve()
sys.path.insert(0,str(SOURCE))
from fastapi import FastAPI
import httpx
from app.web import internal_pengiriman_status as S,pelanggan_rust as reader
@asynccontextmanager
async def lifespan(app):
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 secret=secrets.token_hex(32)
 env={**os.environ,'PADIFLOW_RUST_SECRET':secret,'PADIFLOW_RUST_INSTANCE':secrets.token_hex(16),'TOKIO_WORKER_THREADS':'2','APP_ENV':'production','APP_DEBUG':'false','APP_KEY':'base64:'+base64.b64encode(b'F'*32).decode(),'APP_URL':f'http://127.0.0.1:{port}'}
 process=await asyncio.create_subprocess_exec(os.environ['PF_FIXTURE_BINARY'],'serve','--host','127.0.0.1','--port',str(port),env=env)
 client=httpx.AsyncClient(base_url=f'http://127.0.0.1:{port}',timeout=4,trust_env=False)
 try:
  for _ in range(80):
   try:
    if (await client.get('/up')).status_code==200:break
   except httpx.HTTPError:pass
   assert process.returncode is None
   await asyncio.sleep(.1)
  else:raise AssertionError('Provider Rust not ready')
  reader._KLIEN=client;reader._KUNCI=secret.encode();reader._PROSES=process
  yield
 finally:
  await client.aclose()
  if process.returncode is None:process.terminate();await process.wait()
app=FastAPI(lifespan=lifespan);app.include_router(S.router)
FIXTURE_MODE='normal'
@app.middleware('http')
async def delay(request,call_next):
 if FIXTURE_MODE=='timeout' and request.url.path.startswith('/internal/pengiriman/'):
  await asyncio.sleep(2.4)
 return await call_next(request)
@app.post('/_fixture_mode/{mode}')
async def mode(mode:str):
 global FIXTURE_MODE
 assert mode in ('normal','timeout')
 FIXTURE_MODE=mode
 return {'mode':mode}

@app.get('/_fixture_ready')
async def ready():return {'ready':True}
if __name__=='__main__':
 import uvicorn
 uvicorn.run(app,host='127.0.0.1',port=int(os.environ['FIXTURE_PROVIDER_PORT']),log_level='warning')
