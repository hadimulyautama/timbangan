"""Additional synthetic browser boundaries for the same UI candidate."""
import argparse,asyncio,json
from pathlib import Path
from playwright.async_api import async_playwright,expect
from browser import Fixture,ROOT,ready,click,geometry,same
async def run(args):
 out=args.out.resolve();out.mkdir(parents=True,exist_ok=True);models=json.loads(args.models.read_text());f=Fixture(ROOT,models,out).start();cases=[]
 def record(value):
  cases.append(value);(out/'progress.json').write_text(json.dumps(cases,indent=2))
 async with async_playwright()as p:
  b=await p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
  async def context(width=1280):
   ctx=await b.new_context(viewport={'width':width,'height':844},service_workers='block');await ctx.route('https://**/*',lambda r:r.abort());await ctx.add_init_script("localStorage.setItem('hmu.sidebar.lebar.timbangan','300');sessionStorage.setItem('pembuka','1')");return ctx
  try:
   for width in [1280,390]:
    ctx=await context(width);page=await ctx.new_page()
    try:
     await page.goto(f.origin+'/timbangan/');await ready(page,'/timbangan/');react=await geometry(page)
     await page.goto(f.origin+'/timbangan/?mode=native');await expect(page.locator('main h1')).to_have_text('Native Pos Timbang');native=await geometry(page)
     if width>=900:
      same(react['nav'],native['nav'])
      for a,n in zip(react['links'],native['links']):same(a,n)
     else:
      same(react['bottom'],native['bottom']);await page.get_by_role('button',name='Buka menu',exact=True).click();await expect(page.locator('#menu-timbang')).to_be_visible();await page.keyboard.press('Escape');await expect(page.get_by_role('button',name='Buka menu',exact=True)).to_be_focused()
     await page.screenshot(path=str(out/f'native-{width}.png'));record(dict(name='native-react-geometry-'+str(width),passed=True))
    finally:await ctx.close()
   for path,mode in [('/timbangan/tiket','native'),('/timbangan/tiket','flag-off')]:
    ctx=await context();page=await ctx.new_page()
    try:
     await page.goto(f.origin+'/timbangan/');await ready(page,'/timbangan/');await page.evaluate('window.__document=document');f.overrides[path]=mode;await click(page,path,1280)
     if mode=='native':await expect(page.locator('main h1')).to_have_text('Native Tiket Aktif')
     else:await ready(page,path)
     assert not await page.evaluate('document===window.__document');record(dict(name='official-fallback-'+mode,passed=True))
    finally:f.overrides.clear();await ctx.close()
   ctx=await context();page=await ctx.new_page()
   try:
    await page.goto(f.origin+'/timbangan/');await ready(page,'/timbangan/');await page.evaluate('window.__document=document');f.fail='/timbangan/api/v1/antrean/konteks';await click(page,'/timbangan/tiket',1280);await expect(page.locator('.tf-navigation-status--error')).to_be_visible();assert await page.evaluate('document===window.__document');assert page.url.endswith('/timbangan/');f.fail=None;await click(page,'/timbangan/tiket',1280);await ready(page,'/timbangan/tiket');assert await page.evaluate('document===window.__document');record(dict(name='failed-read-retains-document-then-retry',passed=True))
   finally:f.fail=None;await ctx.close()
   ctx=await context();page=await ctx.new_page()
   try:
    await page.goto(f.origin+'/timbangan/');await ready(page,'/timbangan/');await page.evaluate('window.__document=document');f.company=42;await click(page,'/timbangan/tiket',1280);await ready(page,'/timbangan/tiket');await expect(page.locator('.bawah__nama')).to_have_text('Operator Sintetis 42');assert not await page.evaluate('document===window.__document');record(dict(name='changed-company-forces-official-session-load',passed=True))
   finally:f.company=41;await ctx.close()
   ctx=await context();page=await ctx.new_page()
   try:
    await page.goto(f.origin+'/timbangan/');await ready(page,'/timbangan/');await page.evaluate('window.__document=document');f.delay=.25;await click(page,'/timbangan/tiket',1280);await click(page,'/timbangan/transaksi',1280);await ready(page,'/timbangan/transaksi');await page.wait_for_timeout(700);assert '/timbangan/transaksi'in page.url and await page.evaluate('document===window.__document');record(dict(name='rapid-click-late-response-does-not-win',passed=True))
   finally:f.delay=.08;await ctx.close()
   ctx=await context(390);page=await ctx.new_page()
   try:
    await page.goto(f.origin+'/timbangan/transaksi');await ready(page,'/timbangan/transaksi');await page.evaluate('window.scrollTo(0,document.documentElement.scrollHeight)');last=page.locator('.rh-actions a').last;await last.scroll_into_view_if_needed();await last.click(trial=True);r=await last.bounding_box();nav=await page.locator('.tf-bottom').bounding_box();assert r and nav and r['y']+r['height']<=nav['y']+.5;before=await page.evaluate('scrollY');await click(page,'/timbangan/',390);await ready(page,'/timbangan/');await page.go_back();await ready(page,'/timbangan/transaksi');await expect(page.locator('.rh-actions a').last).to_be_in_viewport();after=await page.evaluate('scrollY');assert abs(before-after)<2,(before,after);record(dict(name='history-last-action-and-back-scroll',passed=True,before=before,after=after))
   finally:await ctx.close()
   assert not[r for r in f.requests if r['method']!='GET'];proof=dict(outcome='PASS',cases=cases,production=False,writes=0,db_used=False,physical_iphone=False);(out/'result.json').write_text(json.dumps(proof,indent=2));print(json.dumps(dict(outcome='PASS',cases=len(cases),writes=0)))
  finally:await b.close();f.close()
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--models',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--chromium',required=True);asyncio.run(run(a.parse_args()))
