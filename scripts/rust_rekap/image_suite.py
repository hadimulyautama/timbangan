"""Exact candidate Linux image and source-rebuild rollback, never historical digest."""
import asyncio,json,os,subprocess,uuid
from pathlib import Path
import httpx
BASE='c40cb257746b99d69fed2da21f2ab07e313a356d'
def docker(*args):
    r=subprocess.run(['docker',*args],capture_output=True,text=True,timeout=60)
    assert r.returncode==0,r.stderr[-900:];return r.stdout.strip()
async def run_images(root,security,company):
    if company!=41:return
    path=Path(os.environ['FIXTURE_PRIVATE'])/'image.env'
    allowed=['DATABASE_URL','TIMBANGAN_SECRET_KEY','SECRET_KEY','HMU_COMPANY_ID','HMU_RUANG_DATA','HMU_SESI_LAMA_SAMPAI','APP_TIMEZONE','PRODUKSI_API_URL','PRODUKSI_WEB_URL','PRODUKSI_API_TOKEN','INTERNAL_API_TOKEN']
    path.write_text('\n'.join(k+'='+os.environ[k] for k in allowed)+'\nCONSOLE_WEBSITE_URL=\nKLEDO_API_KEY=\nPORT=18080\n');path.chmod(0o600)
    cycles=[]
    try:
        for index,(image,flag,rust) in enumerate([('tf-rekap-baseline','1','1'),('tf-rekap-candidate','1','1'),('tf-rekap-baseline','1','1'),('tf-rekap-candidate','0','1'),('tf-rekap-candidate','1','0')]):
            name='uji-rekap-image-'+uuid.uuid4().hex[:12];cid=None
            try:
                cid=docker('run','--detach','--name',name,'--network','host','--memory','1024m','--memory-swap','1024m','--cpus','2','--env-file',str(path),'-e','TERAFLOW_REACT_REKAP='+flag,'-e','TERAFLOW_RUST_RIWAYAT='+rust,image,'python','-m','uvicorn','app.timbangan.main:app','--host','0.0.0.0','--port','18080')
                async with httpx.AsyncClient(base_url='http://127.0.0.1:18080',trust_env=False,timeout=10,cookies={security.NAMA_COOKIE:security.buat_token_bersama(12,versi=1)}) as c:
                    for _ in range(150):
                        try:
                            h=await c.get('/health')
                            if h.status_code==200 and h.json()['status']=='ok':break
                        except httpx.HTTPError:pass
                        await asyncio.sleep(.2)
                    else:raise AssertionError('Image startup timeout')
                    baseline=image.endswith('baseline');expected=BASE if baseline else os.environ['GITHUB_SHA']
                    assert h.json()['build']['commit']==expected and h.json()['skema']['selaras']
                    docker('exec',name,'python','-c',"from pathlib import Path;assert not Path('/app/scripts/rust_rekap').exists()")
                    native=await c.get('/timbangan/laporan?mode=native');assert native.status_code==200 and 'data-ringkasan="jumlah"' in native.text
                    shell=await c.get('/timbangan/laporan')
                    if baseline or flag=='0':assert 'x-teraflow-frontend' not in shell.headers
                    else:assert shell.headers['x-teraflow-frontend']=='react-rekap-v1' and 'Memuat Rekap' in shell.text
                    r=await c.get('/timbangan/api/v1/rekap')
                    if baseline:assert r.status_code==404
                    else:
                        assert r.status_code==200 and r.json()['ringkasan']['perlu_periksa']==51
                        assert r.headers['x-teraflow-rekap-reader']==('laravel-rust' if rust=='1' else 'native')
                        if index==1:
                            denied=await c.get('/timbangan/api/v1/rekap',cookies={security.NAMA_COOKIE:'invalid'});assert denied.status_code==401
                    for version in (1,2,3):
                        old=await c.get(f'/timbangan/api/v{version}/detail',params={'id':1});assert old.status_code==200 and old.json()['state'] in ('native','detail')
                        if old.json()['state']=='detail':assert old.json()['ticket']['id']==1
                    cycles.append({'image':image,'image_id':docker('image','inspect',image,'--format','{{.Id}}'),'commit':expected,'feature':flag,'rust':rust,'startup':True,'old_api_preserved':True})
            finally:
                if cid:
                    (root/(name+'.log')).write_text(docker('logs',name));docker('stop','--time','8',name);docker('rm',name)
        (root/'image-recovery.json').write_text(json.dumps({'cycles':cycles,'rollback':'Source rebuild #40, not historical production image; official Railway rollback kept separately','production':False},indent=2))
    finally:path.unlink(missing_ok=True)
