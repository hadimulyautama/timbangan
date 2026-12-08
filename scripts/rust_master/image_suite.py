import asyncio,os,json,subprocess
import common_master as C

def docker(*args):
 p=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=50)
 assert p.returncode==0,p.stderr[-900:];return p.stdout.strip()
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();path=C.ROOT/'private/master-image.env'
 path.write_text('\n'.join(k+'='+str(v) for k,v in dict(DATABASE_URL=C.cfg['url'],TIMBANGAN_SECRET_KEY=C.cfg['secret'],SECRET_KEY=C.cfg['secret'],HMU_COMPANY_ID=C.cfg['company'],HMU_RUANG_DATA=C.cfg['room'],HMU_SESI_LAMA_SAMPAI=0,APP_TIMEZONE='Asia/Jakarta',PORT=18080,PRODUKSI_API_URL='',INTERNAL_API_TOKEN='',CONSOLE_WEBSITE_URL='',HMU_MONITORING_ENABLED=0).items())+'\n');path.chmod(0o600)
 hashes=[];cycles=[]
 try:
  for n,(image,flag,expected) in enumerate([('tf-rust-baseline','0',None),('tf-rust-candidate','1','laravel-rust'),('tf-rust-baseline','0',None),('tf-rust-candidate','0','native')]):
   name='uji-master-image-'+str(n);cid=None
   try:
    cid=docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(path),'-e','TERAFLOW_RUST_MASTER='+flag,'-e','TERAFLOW_RUST_RIWAYAT=1',image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
    async with C.httpx.AsyncClient(base_url='http://127.0.0.1:18080',trust_env=False,timeout=10,cookies={C.security.NAMA_COOKIE:C.security.buat_token(pairs[0][0].id)}) as c:
     for _ in range(150):
      try:
       h=await c.get('/health')
       if h.status_code==200 and h.json()['status']=='ok':break
      except C.httpx.HTTPError:pass
      await asyncio.sleep(.2)
     else:raise AssertionError('Image startup timeout')
     expected_commit='9ade5692505bc320593ee5ae4de24a51d947f7ea' if image=='tf-rust-baseline' else os.environ['GITHUB_SHA']
     assert h.json()['build']['commit']==expected_commit,'Wrong image source commit'
     await c.get('/timbangan/masuk');r=await c.get('/timbangan/pilih/MASUK')
     assert r.status_code==200 and r.headers.get('x-teraflow-master-reader')==expected
     from bs4 import BeautifulSoup
     import hashlib
     nodes=BeautifulSoup(r.text,'html.parser').select('a.pilihan[href*="/timbang/"]')
     payload=[(n.get('href'),' '.join(n.get_text(' ',strip=True).split())) for n in nodes]
     assert payload,'Real image must render eligible choices'
     hashes.append(hashlib.sha256(json.dumps(payload,ensure_ascii=False).encode()).hexdigest());assert hashes[-1]==hashes[0]
     assert (await c.get('/timbangan/acuan')).headers['x-teraflow-acuan-reader']=='laravel-rust'
     assert (await c.get('/timbangan/transaksi')).headers['x-teraflow-riwayat-reader']=='laravel-rust'
     assert (await c.get('/api/v1/master-penimbangan')).status_code==404
     cycles.append(dict(image=image,commit=expected_commit,image_id=docker('image','inspect',image,'--format','{{.Id}}'),flag=flag,reader=expected,payload_hash=hashes[-1]))
   finally:
    if cid:
     (C.ROOT/'evidence'/('master-image-'+str(n)+'.log')).write_text(docker('logs',name));docker('stop','--time','8',name);docker('rm',name)
  assert before==await C.snapshot()
  C.receipt('master-images.json',dict(cycles=cycles,business_unchanged=True,baseline='source rebuild9ade5692, not original historical production image'))
  print('Master image startup/rollback 4 PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
