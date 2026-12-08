"""Exact candidate image and explicitly labelled source-rebuild rollback."""
import asyncio,os,json,subprocess
import common_antrean as C
from bs4 import BeautifulSoup
BASE='fb29982ce89a10e3b039bccb808c93ded26af879'
def docker(*args):
 p=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=60);assert p.returncode==0,p.stderr[-900:];return p.stdout.strip()
def cards(html):
 return [(x.get('href'),' '.join(x.get_text(' ',strip=True).split())) for x in BeautifulSoup(html,'html.parser').select('[data-ticket-results] a.tf-ticket')]
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();envfile=C.ROOT/'private/antrean-image.env'
 envfile.write_text('\n'.join(k+'='+str(v) for k,v in dict(DATABASE_URL=C.cfg['url'],TIMBANGAN_SECRET_KEY=C.cfg['secret'],SECRET_KEY=C.cfg['secret'],HMU_COMPANY_ID=C.cfg['company'],HMU_RUANG_DATA=C.cfg['room'],HMU_SESI_LAMA_SAMPAI=0,APP_TIMEZONE='Asia/Jakarta',PORT=18080,PRODUKSI_API_URL='',INTERNAL_API_TOKEN='',CONSOLE_WEBSITE_URL='',HMU_MONITORING_ENABLED=0).items())+'\n');envfile.chmod(0o600)
 cycles=[];native_cards=None
 try:
  for n,(image,enabled) in enumerate([('tf-antrean-baseline',False),('tf-antrean-candidate',True),('tf-antrean-baseline',False),('tf-antrean-candidate',False)]):
   name='uji-antrean-image-'+str(n);cid=None
   try:
    cid=docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(envfile),'-e','TERAFLOW_REACT_ANTREAN='+('1' if enabled else '0'),'-e','TERAFLOW_RUST_ANTREAN='+('1' if enabled else '0'),image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
    async with C.httpx.AsyncClient(base_url='http://127.0.0.1:18080',trust_env=False,timeout=10,cookies={C.security.NAMA_COOKIE:C.security.buat_token(pairs[0][0].id)}) as c:
     for _ in range(150):
      try:
       h=await c.get('/health')
       if h.status_code==200 and h.json()['status']=='ok':break
      except C.httpx.HTTPError:pass
      await asyncio.sleep(.2)
     else:raise AssertionError('Image startup timeout')
     expected=BASE if image.endswith('baseline') else os.environ['GITHUB_SHA'];assert h.json()['build']['commit']==expected
     r=await c.get('/timbangan/tiket?tab=partai');assert r.status_code==200
     if not enabled:
      actual=cards(r.text);assert actual
      if native_cards is None:native_cards=actual
      assert native_cards==actual
     else:
      assert r.headers.get('x-teraflow-frontend')=='react-antrean-v1'
      assets=BeautifulSoup(r.text,'html.parser').select('script[src],link[rel=stylesheet]');assert len(assets)>=2
      for a in assets:assert (await c.get(a.get('src') or a['href'])).status_code==200
      data=await c.get(C.API);assert data.headers.get('x-teraflow-antrean-reader')=='laravel-rust';assert len(data.json()['baris'])==20
      expected_ids=[int(href.rsplit('/',1)[1]) for href,_ in native_cards[:20]];assert [b['id'] for b in data.json()['baris']]==expected_ids
     if image.endswith('candidate'):
      denied=await c.get(C.API,cookies={C.security.NAMA_COOKIE:'expired'});assert denied.status_code==401
      if not enabled:assert (await c.get(C.API)).headers['x-teraflow-antrean-reader']=='native'
     assert (await c.get('/timbangan/acuan')).headers.get('x-teraflow-acuan-reader')=='laravel-rust'
     assert (await c.get('/timbangan/transaksi')).headers.get('x-teraflow-riwayat-reader')=='laravel-rust'
     assert (await c.get('/timbangan/pilih/MASUK')).headers.get('x-teraflow-master-reader')=='laravel-rust'
     cycles.append(dict(image=image,image_id=docker('image','inspect',image,'--format','{{.Id}}'),source_commit=expected,react=enabled,api_reader='laravel-rust' if enabled else 'native-or-baseline',startup=True,readers_preserved=True))
   finally:
    if cid:
     (C.ROOT/'evidence'/f'antrean-image-{n}.log').write_text(docker('logs',name));docker('stop','--time','8',name);docker('rm',name)
  assert before==await C.snapshot();C.receipt('antrean-image-recovery.json',dict(cycles=cycles,business_unchanged=True,rollback_proof='Baseline #35 source rebuild, not original historical production image. Official Railway retained deployment rollback is a separate preflight requirement.'))
 finally:await C.close(pairs)
asyncio.run(main())
