"""Headless browser on owned app/DB only; no user browser or physical device."""
import asyncio,json,os,socket,subprocess,uuid
from pathlib import Path
from urllib.parse import urlencode,urlsplit,parse_qs
import httpx,uvicorn
from playwright.async_api import async_playwright
async def run(app,security,tid,company):
 root=Path(os.environ['UJI_SHIP_OUT']).resolve();(root/'screenshots').mkdir(exist_ok=True)
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='warning',access_log=False));task=asyncio.create_task(server.serve())
 results=[]
 try:
  for _ in range(100):
   if server.started:break
   await asyncio.sleep(.05)
  assert server.started
  base=f'http://127.0.0.1:{port}';back=f'/timbangan/transaksi?hal=2&per_halaman=20&cari=fixture#rh-tiket-{tid}'
  async with async_playwright() as p:
   kinds=[('chromium',p.chromium),('webkit',p.webkit)]
   for name,kind in kinds:
    browser=await kind.launch()
    try:
     for width in (320,390,1440):
      for role in (1,2,3):
       context=await browser.new_context(viewport={'width':width,'height':900},device_scale_factor=1)
       try:
        await context.add_cookies([dict(name=security.NAMA_COOKIE,value=security.buat_token_bersama(10+role,versi=1),url=base,httpOnly=True,sameSite='Lax')])
        page=await context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        await page.goto(base+f'/timbangan/transaksi/{tid}?'+urlencode({'kembali':back}),wait_until='networkidle')
        await page.locator(f'[data-detail-pengiriman="{tid}"]').wait_for(state='visible',timeout=15000)
        assert await page.get_by_text('4.000,00 kg',exact=True).count()>=2
        assert await page.get_by_text('Verifikasi PadiFlow belum selesai',exact=True).is_visible()
        assert await page.locator('main form').count()==0
        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(name,width,'overflow')
        await page.locator('#shipping-perhitungan > summary').click()
        await page.get_by_text('Total tara seluruh pengurang',exact=True).wait_for(state='visible')
        assert '18,50 kg' in await page.get_by_text('Total tara seluruh pengurang',exact=True).locator('..').inner_text()
        await page.locator('#shipping-jejak > summary').click()
        assert await page.get_by_text('Belum ada catatan cetak.',exact=True).is_visible()
        if company==41 and role==1:
         await page.screenshot(path=str(root/'screenshots'/f'{name}-{width}.png'),full_page=True)
        if width==390 and role==1:
         async with httpx.AsyncClient(base_url=os.environ['PRODUKSI_API_URL'],trust_env=False) as controls:
          await controls.post('/_fixture_mode/timeout')
          await page.get_by_role('button',name='Perbarui status',exact=True).click()
          await page.get_by_text('Status PadiFlow belum dapat dibaca',exact=True).wait_for(state='visible',timeout=15000)
          assert await page.get_by_text('4.000,00 kg',exact=True).count()>=2
          await controls.post('/_fixture_mode/normal')
          await page.get_by_role('button',name='Coba lagi',exact=True).click()
          await page.get_by_text('Verifikasi PadiFlow belum selesai',exact=True).wait_for(state='visible',timeout=15000)
         assert await page.locator('#shipping-perhitungan').get_attribute('open') is not None
         await page.reload(wait_until='networkidle');await page.locator(f'[data-detail-pengiriman="{tid}"]').wait_for(state='visible')
        await page.get_by_role('link',name='Kembali',exact=True).click();await page.wait_for_load_state('networkidle')
        target=urlsplit(page.url);params=parse_qs(target.query)
        assert target.path=='/timbangan/transaksi' and params['per_halaman']==['20'] and params['cari']==['fixture']
        assert not errors,errors
        results.append(dict(browser=name,width=width,role=role,back=True,no_overflow=True,no_pageerrors=True))
        (root/f'browser-progress-{company}.json').write_text(json.dumps(dict(company=company,cases=results),indent=2))
       finally:await context.close()
    finally:await browser.close()
  (root/f'browser-{company}.json').write_text(json.dumps(dict(company=company,cases=results,physical_phone=False,physical_safari=False,production=False),indent=2))
 finally:
  server.should_exit=True;await task
