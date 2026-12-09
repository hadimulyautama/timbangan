"""Linux source image baseline/candidate/rollback; never historical digest proof."""
import asyncio,json,os,subprocess,uuid
from pathlib import Path
import httpx
BASE='d2f661f600d91bf825377c00352a312610ba3d22'
def docker(*args):
 r=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=60)
 assert r.returncode==0,r.stderr[-900:];return r.stdout.strip()
async def run_images(root,security,tid,company):
 if company!=41:return
 path=Path(os.environ['FIXTURE_PRIVATE'])/'image.env'
 allowed=['DATABASE_URL','TIMBANGAN_SECRET_KEY','SECRET_KEY','HMU_COMPANY_ID','HMU_RUANG_DATA','HMU_SESI_LAMA_SAMPAI','APP_TIMEZONE','PRODUKSI_API_URL','PRODUKSI_WEB_URL','PRODUKSI_API_TOKEN','INTERNAL_API_TOKEN']
 path.write_text('\n'.join(k+'='+os.environ[k] for k in allowed)+'\nCONSOLE_WEBSITE_URL=\nPORT=18080\n');path.chmod(0o600)
 report=[]
 try:
  for image,flag,reader in [('tf-shipping-baseline','1','1'),('tf-shipping-candidate','1','1'),('tf-shipping-baseline','1','1'),('tf-shipping-candidate','0','1'),('tf-shipping-candidate','1','0')]:
   name='uji-shipping-'+uuid.uuid4().hex[:12];cid=None
   try:
    cid=docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(path),'-e','TERAFLOW_REACT_DETAIL_PENGIRIMAN='+flag,'-e','TERAFLOW_RUST_RIWAYAT='+reader,image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
    async with httpx.AsyncClient(base_url='http://127.0.0.1:18080',trust_env=False,timeout=10,cookies={security.NAMA_COOKIE:security.buat_token_bersama(11,versi=1)}) as c:
     for _ in range(150):
      try:
       h=await c.get('/health')
       if h.status_code==200 and h.json()['status']=='ok':break
      except httpx.HTTPError:pass
      await asyncio.sleep(.2)
     else:raise AssertionError('Image startup timeout')
     baseline=image.endswith('baseline');expected=BASE if baseline else os.environ['GITHUB_SHA']
     assert h.json()['build']['commit']==expected
     docker('exec',name,'python','-c',"from pathlib import Path;assert not Path('/app/scripts/rust_detail_pengiriman').exists()")
     native=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert native.status_code==200 and '2 pelanggan · 4 baris barang' in native.text
     for version in (1,2,3):
      old=await c.get(f'/timbangan/api/v{version}/detail',params={'id':tid});assert old.status_code==200 and old.json()['state']=='native'
     r=await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})
     if baseline:assert r.status_code==404
     elif flag=='0' or reader=='0':assert r.json()['state']=='native' and r.json()['ticket'] is None
     else:
      assert r.json()['ticket']['status_padiflow']['data']['kode']=='menunggu' and r.headers['x-teraflow-detail-reader']=='laravel-rust'
      denied=await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid},cookies={security.NAMA_COOKIE:'invalid'});assert denied.status_code==401
     report.append({'image':image,'image_id':docker('image','inspect',image,'--format','{{.Id}}'),'commit':expected,'feature':flag,'rust':reader,'startup':True,'old_api_preserved':True})
   finally:
    if cid:
     (root/(name+'.log')).write_text(docker('logs',name));docker('stop','--time','8',name);docker('rm',name)
  (root/'image-recovery.json').write_text(json.dumps({'cycles':report,'rollback':'Source rebuild #39, not historical production image; official Railway deployment retained separately','production':False},indent=2))
 finally:path.unlink(missing_ok=True)
