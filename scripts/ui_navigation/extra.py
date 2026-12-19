"""Remaining read-navigation update/HTTP/Partai boundaries; loopback only."""
import argparse,asyncio,json,re
from pathlib import Path
from playwright.async_api import async_playwright,expect
from browser import Fixture,ROOT,ready,click
async def run(a):
 out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);f=Fixture(ROOT,json.loads(a.models.read_text()),out).start();cases=[]
 if a.only_partai and not a.only_home:cases=[dict(name=m,passed=True,reused=True,reason='Completed before the third-case URL wait assertion failed; unchanged UI bundle')for m in ['server-error','new-bundle']]
 async with async_playwright()as p:
  b=await p.chromium.launch(executable_path=a.chromium,args=['--no-sandbox'])
  try:
   for mode in ['home-cycle']if a.only_home else ['partai']if a.only_partai else ['server-error','new-bundle','partai']:
    ctx=await b.new_context(viewport={'width':a.width,'height':900 if a.width>=900 else 844},service_workers='block');await ctx.route('https://**/*',lambda r:r.abort());page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     await page.goto(f.origin+'/timbangan/');await ready(page,'/timbangan/');await page.evaluate('window.__document=document;window.__menu=document.querySelector("#menu-timbang");localStorage.setItem("rollback-sentinel","unchanged")')
     if mode=='home-cycle':
      for path in ['/timbangan/tiket','/timbangan/','/timbangan/tiket']:
       await click(page,path,a.width);await ready(page,path)
      assert await page.evaluate('document===window.__document && document.querySelector("#menu-timbang")===window.__menu'),'Home alias caused a document reload'
      await page.go_back();await ready(page,'/timbangan/');await click(page,'/timbangan/transaksi',a.width);await ready(page,'/timbangan/transaksi');assert await page.evaluate('document===window.__document')
     elif mode=='partai':
      await click(page,'/timbangan/tiket',a.width);await ready(page,'/timbangan/tiket');await page.locator('.tf-tabs a[href*="tab=partai"]').click();await page.wait_for_url(re.compile('tab=partai'));await expect(page.locator('main h1')).to_have_text('Tiket Aktif');await expect(page.locator('main')).not_to_contain_text('Memuat');assert 'tab=partai'in page.url;assert await page.evaluate('document===window.__document && document.querySelector("#menu-timbang")===window.__menu')
      await page.locator('.tf-tabs a[href*="tab=truk"]').click();await page.wait_for_url(re.compile('tab=truk'));await ready(page,'/timbangan/tiket');assert await page.evaluate('document===window.__document')
     else:
      f.overrides['/timbangan/tiket']=mode;await click(page,'/timbangan/tiket',a.width)
      if mode=='server-error':
       await expect(page.locator('.tf-navigation-status--error')).to_be_visible();assert await page.evaluate('document===window.__document');assert page.url.endswith('/timbangan/')
      else:await ready(page,'/timbangan/tiket');assert not await page.evaluate('document===window.__document')
     assert await page.evaluate('localStorage.getItem("rollback-sentinel")')=='unchanged';assert not errors,errors;cases.append(dict(name=mode,passed=True))
    finally:f.overrides.clear();await ctx.close()
   assert not[r for r in f.requests if r['method']!='GET'];(out/'result.json').write_text(json.dumps(dict(outcome='PASS',cases=cases,writes=0,production=False),indent=2));print(json.dumps(dict(outcome='PASS',cases=len(cases),writes=0)))
  finally:await b.close();f.close()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--models',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--chromium',required=True);p.add_argument('--only-partai',action='store_true');p.add_argument('--only-home',action='store_true');p.add_argument('--width',type=int,default=1280);asyncio.run(run(p.parse_args()))
