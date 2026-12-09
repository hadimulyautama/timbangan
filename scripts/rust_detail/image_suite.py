"""Candidate image startup/rollback against #36 source rebuild, no publication."""
import asyncio,os,json,subprocess
import common_detail as C
BASE='c782f05d08274875ccb10328134fa4517c67f0a9'
def docker(*args):
 p=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=60);assert p.returncode==0,p.stderr[-900:];return p.stdout.strip()
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();envfile=C.ROOT/'private/detail-image.env'
 envfile.write_text('\n'.join(k+'='+str(v) for k,v in dict(DATABASE_URL=C.cfg['url'],TIMBANGAN_SECRET_KEY=C.cfg['secret'],SECRET_KEY=C.cfg['secret'],HMU_COMPANY_ID=C.cfg['company'],HMU_RUANG_DATA=C.cfg['room'],HMU_SESI_LAMA_SAMPAI=0,APP_TIMEZONE='Asia/Jakarta',PORT=18080,PRODUKSI_API_URL='',INTERNAL_API_TOKEN='',CONSOLE_WEBSITE_URL='',HMU_MONITORING_ENABLED=0).items())+'\n');envfile.chmod(0o600)
 cycles=[];native_cards=None
 try:
  for n,(image,enabled) in enumerate([('tf-detail-baseline',False),('tf-detail-candidate',True),('tf-detail-baseline',False),('tf-detail-candidate',False)]):
   name='uji-detail-image-'+str(n);cid=None
   try:
    cid=docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(envfile),'-e','TERAFLOW_REACT_DETAIL='+('1' if enabled else '0'),'-e','TERAFLOW_RUST_DETAIL='+('1' if enabled else '0'),image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
    async with C.httpx.AsyncClient(base_url='http://127.0.0.1:18080',trust_env=False,timeout=10,cookies={C.security.NAMA_COOKIE:C.security.buat_token(pairs[0][0].id)}) as c:
     for _ in range(150):
      try:
       h=await c.get('/health')
       if h.status_code==200 and h.json()['status']=='ok':break
      except C.httpx.HTTPError:pass
      await asyncio.sleep(.2)
     else:raise AssertionError('Image startup timeout')
     expected=BASE if image.endswith('baseline') else os.environ['GITHUB_SHA'];assert h.json()['build']['commit']==expected
     ident=json.loads((C.ROOT/'evidence'/f'{C.tenant}-detail-seed.json').read_text())['ids']['open']
     r=await c.get('/timbangan/transaksi/'+str(ident));assert r.status_code==200
     if enabled:
      assert r.headers.get('x-teraflow-frontend')=='react-detail-v1'
      data=await c.get(C.API,params={'id':ident});assert data.headers['x-teraflow-detail-reader']=='laravel-rust'
      assert data.json()['ticket']['id']==ident
     else:
      assert 'x-teraflow-frontend' not in r.headers and 'DETAIL-'+C.tenant+'-open' in r.text
      if image.endswith('candidate'):
       data=await c.get(C.API,params={'id':ident});assert data.headers['x-teraflow-detail-reader']=='native'
     if image.endswith('candidate'):
      assert (await c.get(C.API,params={'id':ident},cookies={C.security.NAMA_COOKIE:'expired'})).status_code==401
     assert (await c.get('/timbangan/acuan')).headers.get('x-teraflow-acuan-reader')=='laravel-rust'
     assert (await c.get('/timbangan/transaksi')).headers.get('x-teraflow-riwayat-reader')=='laravel-rust'
     assert (await c.get('/timbangan/pilih/MASUK')).headers.get('x-teraflow-master-reader')=='laravel-rust'
     cycles.append(dict(image=image,image_id=docker('image','inspect',image,'--format','{{.Id}}'),source_commit=expected,react=enabled,api_reader='laravel-rust' if enabled else 'native-or-baseline',startup=True,readers_preserved=True))
   finally:
    if cid:
     (C.ROOT/'evidence'/f'detail-image-{n}.log').write_text(docker('logs',name));docker('stop','--time','8',name);docker('rm',name)
  assert before==await C.snapshot();C.receipt('detail-image-recovery.json',dict(cycles=cycles,business_unchanged=True,rollback_proof='Baseline #36 source rebuild, not original historical production image. Official Railway retained deployment rollback is a separate preflight requirement.'))
 finally:await C.close(pairs)
asyncio.run(main())
