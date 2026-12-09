"""#38 source rebuild rollback, old data/API preserved, no image publication."""
import asyncio,os,json,subprocess
import common_detail as C
BASE='701d21d51f883d507c88cbfa7a690f0682b72c22'
def docker(*args):
 p=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=60);assert p.returncode==0,p.stderr[-900:];return p.stdout.strip()
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();envfile=C.ROOT/'private/pemeriksaan-image.env'
 envfile.write_text('\n'.join(k+'='+str(v) for k,v in dict(DATABASE_URL=C.cfg['url'],TIMBANGAN_SECRET_KEY=C.cfg['secret'],SECRET_KEY=C.cfg['secret'],HMU_COMPANY_ID=C.cfg['company'],HMU_RUANG_DATA=C.cfg['room'],HMU_SESI_LAMA_SAMPAI=0,APP_TIMEZONE='Asia/Jakarta',PORT=18080,PRODUKSI_API_URL='',INTERNAL_API_TOKEN='',CONSOLE_WEBSITE_URL='',HMU_MONITORING_ENABLED=0).items())+'\n');envfile.chmod(0o600)
 ids=json.loads((C.ROOT/'evidence'/f'{C.tenant}-pemeriksaan-seed.json').read_text())['ids'];partai=json.loads((C.ROOT/'evidence'/f'{C.tenant}-detail-seed.json').read_text())['ids']['open'];cycles=[]
 try:
  for n,(image,frontend,rust) in enumerate([('tf-pemeriksaan-baseline',True,True),('tf-pemeriksaan-candidate',True,True),('tf-pemeriksaan-baseline',True,True),('tf-pemeriksaan-candidate',False,True),('tf-pemeriksaan-candidate',True,False)]):
   name='uji-pemeriksaan-image-'+str(n);cid=None
   try:
    cid=docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(envfile),'-e','TERAFLOW_REACT_DETAIL_PEMERIKSAAN='+('1' if frontend else '0'),'-e','TERAFLOW_RUST_DETAIL_PEMERIKSAAN='+('1' if rust else '0'),image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
    async with C.httpx.AsyncClient(base_url='http://127.0.0.1:18080',trust_env=False,timeout=10,cookies={C.security.NAMA_COOKIE:C.security.buat_token(pairs[0][0].id)}) as c:
     for _ in range(150):
      try:
       h=await c.get('/health')
       if h.status_code==200 and h.json()['status']=='ok':break
      except C.httpx.HTTPError:pass
      await asyncio.sleep(.2)
     else:raise AssertionError('Startup timeout')
     baseline=image.endswith('baseline');expected=BASE if baseline else os.environ['GITHUB_SHA'];assert h.json()['build']['commit']==expected
     assert 'EXAM-'+C.tenant+'-closed' in (await c.get('/timbangan/transaksi/'+str(ids['closed'])+'?mode=native')).text
     old=await c.get('/timbangan/api/v2/detail',params={'id':ids['closed']});assert old.json()['state']=='native' and old.json()['contract']==2
     assert (await c.get('/timbangan/api/v1/detail',params={'id':partai})).json()['state']=='detail'
     new=await c.get(C.API,params={'id':ids['closed']})
     if baseline:assert new.status_code==404
     elif not frontend:assert new.json()['state']=='native' and new.json()['ticket'] is None
     else:
      assert new.json()['contract']==3 and new.json()['ticket']['id']==ids['closed']
      assert new.headers['x-teraflow-detail-reader']==('laravel-rust' if rust else 'native')
     if not baseline:assert (await c.get(C.API,params={'id':ids['closed']},cookies={C.security.NAMA_COOKIE:'expired'})).status_code==401
     assert (await c.get('/timbangan/transaksi')).headers.get('x-teraflow-riwayat-reader')=='laravel-rust'
     cycles.append(dict(image=image,source_commit=expected,image_id=docker('image','inspect',image,'--format','{{.Id}}'),pemeriksaan_frontend=frontend,pemeriksaan_rust=rust,old_contract_preserved=True,startup=True))
   finally:
    if cid:
     (C.ROOT/'evidence'/f'pemeriksaan-image-{n}.log').write_text(docker('logs',name));docker('stop','--time','8',name);docker('rm',name)
  assert before==await C.snapshot();C.receipt('pemeriksaan-image-recovery.json',dict(cycles=cycles,business_unchanged=True,rollback_proof='Source rebuild #38, not historical exact production image; retained Railway deployment separate.'))
 finally:await C.close(pairs)
asyncio.run(main())
