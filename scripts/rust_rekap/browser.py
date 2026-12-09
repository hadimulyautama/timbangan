"""Owned headless contexts; never inspect or alter a user's browser storage."""
import asyncio,json,os,socket,sys
from pathlib import Path
import uvicorn

async def run(app,security,company):
    root=Path(os.environ['UJI_REKAP_OUT']);private=Path(os.environ['FIXTURE_PRIVATE'])
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='warning',access_log=False));task=asyncio.create_task(server.serve())
    manifest=private/f'browser-{company}.json'
    try:
        for _ in range(100):
            if server.started:break
            await asyncio.sleep(.05)
        assert server.started
        from app.timbangan.db import hari_ini
        foreign=security._token.buat_token(security._kunci(),akun_id=12,versi=1,umur_detik=60,ekstra={security.TANDA_BERSAMA:1,'company_id':83-company,'ruang_id':os.environ['HMU_RUANG_DATA']})
        manifest.write_text(json.dumps({'base':f'http://127.0.0.1:{port}','company':company,'today':str(hari_ini()),'cookies':{str(i):security.buat_token_bersama(10+i,versi=1) for i in (1,2,3)},'foreign':foreign}));manifest.chmod(0o600)
        for kind in ('chromium','webkit'):
            if os.environ.get('UJI_REKAP_BROWSER_KIND') and kind!=os.environ['UJI_REKAP_BROWSER_KIND']:continue
            py=os.environ.get('UJI_REKAP_WEBKIT_PYTHON',sys.executable) if kind=='webkit' else sys.executable
            env={**os.environ}
            if kind=='webkit' and os.environ.get('UJI_REKAP_WEBKIT_BROWSERS'):env['PLAYWRIGHT_BROWSERS_PATH']=os.environ['UJI_REKAP_WEBKIT_BROWSERS']
            child=await asyncio.create_subprocess_exec(py,str(Path(__file__).with_name('browser_remote.py')),str(manifest),str(root),kind,env=env,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
            out,err=await child.communicate();(root/f'browser-{company}-{kind}.log').write_bytes(out+err)
            assert child.returncode==0,(kind,err.decode()[-1500:])
    finally:
        manifest.unlink(missing_ok=True);server.should_exit=True;await task
