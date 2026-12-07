"""Playwright-only client; Chromium and compatible macOS WebKit use separate venvs."""
import asyncio,json,os,re,sys
from pathlib import Path
from playwright.async_api import async_playwright,expect
ROOT=Path(os.environ['UJI_RUST_OUT']).resolve()
async def main():
 cfg=json.loads((ROOT/'private/browser.json').read_text());origin=cfg['origin'];engine=sys.argv[1];results=[]
 async with async_playwright() as p:
  browser=await getattr(p,engine).launch()
  try:
   for width in (320,390,1440):
    ctx=await browser.new_context(viewport=dict(width=width,height=850),is_mobile=width<700,has_touch=width<700,service_workers='allow')
    await ctx.add_cookies([dict(name=cfg['cookie_name'],value=cfg['cookie'],url=origin)])
    page=await ctx.new_page();errors=[];readers=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('response',lambda r:readers.append(r.headers.get('x-teraflow-riwayat-reader')) if '/timbangan/transaksi?' in r.url or r.url.endswith('/timbangan/transaksi') else None)
    try:
     first=await page.goto(origin+'/timbangan/transaksi',wait_until='load');assert first.headers['x-teraflow-riwayat-reader']=='laravel-rust'
     await expect(page.locator('.rh-item')).to_have_count(20);await page.locator('#pembuka').wait_for(state='hidden')
     if width<700:
      await ctx.request.get(origin+'/__fixture/fail')
      await page.locator('[data-rh-more]').scroll_into_view_if_needed()
      await expect(page.locator('[data-rh-more-status]')).to_contain_text('belum dapat dibaca')
      await expect(page.locator('.rh-item')).to_have_count(20)
      await page.get_by_role('button',name='Coba lagi',exact=True).click()
      await expect(page.locator('.rh-item')).to_have_count(40)
      ids=await page.locator('.rh-item').evaluate_all('(xs)=>xs.map(x=>x.dataset.riwayatId)');assert len(set(ids))==40
      await page.locator('.rh-item').nth(25).get_by_role('link',name='Detail',exact=False).click()
      await page.wait_for_url(re.compile(r'/timbangan/transaksi/\d+'));await page.locator('#pembuka').wait_for(state='hidden')
      assert 'hal=2' in await page.locator('.bar a[aria-label="Kembali"]').get_attribute('href')
      await page.go_back(wait_until='load');await page.reload(wait_until='load');await expect(page.locator('.rh-item')).to_have_count(20)
     else:
      await page.locator('.rh-pagination a[rel=next]').click();await page.wait_for_url(re.compile(r'[?&]hal=2(?:&|$)'));await expect(page.locator('.rh-item')).to_have_count(20)
     await page.locator('#pembuka').wait_for(state='hidden')
     await page.get_by_label('Jumlah data per halaman').select_option('50');await expect(page.locator('.rh-item')).to_have_count(50)
     assert 'per_halaman=50' in page.url and 'hal=' not in page.url
     await page.locator('#pembuka').wait_for(state='hidden')
     await page.get_by_label('Cari tiket').fill('UJB-000005');await page.get_by_label('Cari tiket').press('Enter')
     await expect(page.locator('.rh-item')).to_have_count(1);await expect(page.locator('.rh-item')).to_contain_text('UJB-000005')
     await page.reload(wait_until='load');await expect(page.locator('.rh-item')).to_have_count(1)
     await page.go_back(wait_until='load');await expect(page.locator('.rh-item')).to_have_count(50)
     await page.go_forward(wait_until='load');await expect(page.locator('.rh-item')).to_have_count(1)
     await page.locator('#pembuka').wait_for(state='hidden')
     assert not await page.evaluate('document.documentElement.scrollWidth>innerWidth')
     assert not errors,errors
     assert readers and all(x=='laravel-rust' for x in readers if x is not None),readers
     await page.screenshot(path=str(ROOT/'evidence'/f'laravel-rust-riwayat-{engine}-{width}.png'),full_page=True)
     results.append(dict(width=width,backend='laravel-rust',successes=readers.count('laravel-rust'),errors=errors,retry=width<700,back_refresh=True))
     print(engine,width,'PASS',flush=True)
    finally:await ctx.close()
  finally:await browser.close()
 (ROOT/'evidence'/f'browser-{engine}.json').write_text(json.dumps(dict(engine=engine,cases=results,physical_device=False),indent=2))
asyncio.run(main())
