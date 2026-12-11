"""Real WebKit against whole source apps; synthetic data only."""
import asyncio,json,os,sys,re
from pathlib import Path
from playwright.async_api import async_playwright,expect
# Standalone subprocesses do not inherit entry.py's in-memory sys.path.
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app.timbangan import security
from app.timbangan.monitoring import Batch
def monitoring_interaction(method,url,body,origin,batch_type):
 # Source hmu_identitas/assets/monitoring.js layar(): /tiket -> tiket,
 # /laporan -> laporan; only /transaksi is lainnya. This is metadata, not
 # a business-write allowlist. Browser errors and all other POSTs still fail.
 if method!='POST' or url!=origin+'/timbangan/monitoring/aktivitas':return None
 try:
  batch=batch_type.model_validate(json.loads(body))
  if not re.fullmatch('[0-9a-f]{64}',batch.cap):return None
  if any(e.jenis!='interaksi' or e.kode!='' or e.layar not in ('tiket','laporan','lainnya') for e in batch.kejadian):return None
  return {'path':'/timbangan/monitoring/aktivitas','events':len(batch.kejadian),'screens':[e.layar for e in batch.kejadian],'kind':'interaksi'}
 except (ValueError,TypeError):return None
OUT=Path(os.environ['UJI_REKAP_OUT']);ORIGIN=os.environ['TF_SHELL_ORIGIN'];MODE=os.environ['TF_SHELL_MODE']
profiles=[]
async def metrics(page):
 return await page.evaluate("""() => {
 const one=s=>{const e=document.querySelector(s);if(!e)return null;const c=getComputedStyle(e),r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,font:c.fontFamily,size:c.fontSize,bg:c.backgroundColor,color:c.color,display:c.display}};
 return {header:one('.bar'),side:one('.bawah'),main:one('main.isi'),bottom:one('.tf-bottom'),title:one('h1'),bg:getComputedStyle(document.body).backgroundColor,font:getComputedStyle(document.body).fontFamily,overflow:document.documentElement.scrollWidth>innerWidth,links:[...document.querySelectorAll('.bawah__isi>a')].map(a=>({href:a.getAttribute('href'),label:a.textContent.trim(),active:a.getAttribute('aria-current')}))};
 }""")
async def main():
 async with async_playwright() as p:
  engine=os.environ.get('TF_SHELL_ENGINE','webkit');assert engine in ('webkit','chromium')
  browser=await getattr(p,engine).launch()
  try:
   variants=[(390,'light'),(1440,'light')] if MODE!='candidate' else [(320,'light'),(390,'light'),(1440,'light'),(390,'dark'),(1440,'dark')]
   if os.environ.get('TF_SHELL_IMAGE_SMOKE')=='1':variants=[(390,'light'),(1440,'light')]
   for width,theme in variants:
    ctx=await browser.new_context(viewport={'width':width,'height':844 if width<900 else 1000},device_scale_factor=1,service_workers='block')
    await ctx.add_cookies([{'name':security.NAMA_COOKIE,'value':security.buat_token_bersama(12,versi=1),'url':ORIGIN}])
    await ctx.add_init_script("localStorage.setItem('pd.tema.timbang',"+json.dumps(theme)+");sessionStorage.setItem('pembuka','1')")
    page=await ctx.new_page();errors=[];writes=[];metadata=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def record(req):
     if req.method in ('GET','HEAD','OPTIONS'):return
     event=monitoring_interaction(req.method,req.url,req.post_data,ORIGIN,Batch)
     if event is None:writes.append(req.url)
     else:metadata.append(event)
    page.on('request',record)
    targets=['partai'] if MODE=='pre-partai' else ['rekap'] if MODE=='pre-rekap' else ['partai','rekap']
    for target in targets:
     url='/timbangan/tiket?tab=partai' if target=='partai' else '/timbangan/laporan'
     await page.goto(ORIGIN+url,wait_until='load')
     await expect(page.locator('h1').first).to_have_text('Tiket Aktif' if target=='partai' else 'Laporan & Pemeriksaan')
     if MODE=='candidate':
      await expect(page.locator('#root .bingkai')).to_be_visible()
      await expect(page.locator('main')).not_to_contain_text('Memuat')
      await expect(page.locator('#menu-timbang a[aria-current=page]')).to_have_attribute('href','/timbangan/tiket' if target=='partai' else '/timbangan/laporan')
      assert await page.locator('.desktop-nav,.topbar,.bottom-nav').count()==0
     else:
      assert await page.locator('#root').count()==0
     await page.screenshot(path=str(OUT/f'{MODE}-{target}-{width}-{theme}.png'),full_page=False)
     m=await metrics(page);assert not m['overflow'],(MODE,target,width,m)
     assert 'IBM Plex Sans' in m['font'];assert m['bg']==('rgb(241, 245, 250)' if theme=='light' else 'rgb(16, 26, 40)'),m
     profiles.append({'mode':MODE,'target':target,'width':width,'theme':theme,'metrics':m})
     if MODE!='candidate':continue
     if width<900:
      await page.get_by_role('button',name='Buka menu',exact=True).click()
      await expect(page.locator('#menu-timbang')).to_be_visible()
      assert await page.locator('.bingkai').evaluate('(e)=>e.inert')
      await page.keyboard.press('Escape')
      await expect(page.get_by_role('button',name='Buka menu',exact=True)).to_be_focused()
      await expect(page.locator('#menu-timbang')).not_to_be_visible()
     else:
      handle=page.get_by_role('separator',name='Ubah lebar sidebar')
      await handle.focus();await page.keyboard.press('ArrowRight')
      assert await handle.get_attribute('aria-valuenow')=='242'
      await page.reload(wait_until='load')
      await expect(page.get_by_role('separator',name='Ubah lebar sidebar')).to_have_attribute('aria-valuenow','242')
      await handle.focus();await page.keyboard.press('ArrowLeft')
     if target=='partai':
      # A real server search then reload/Back; no mocks or implicit Simpan.
      await page.get_by_label('Cari kode atau pihak',exact=True).fill('does-not-exist')
      await page.get_by_role('button',name='Cari',exact=True).click()
      await expect(page.get_by_role('heading',name='Tidak ada tiket yang cocok')).to_be_visible()
      assert 'q=does-not-exist' in page.url
      await page.screenshot(path=str(OUT/f'candidate-empty-{width}-{theme}.png'),full_page=False)
      await page.reload(wait_until='load')
      await expect(page.get_by_role('heading',name='Tidak ada tiket yang cocok')).to_be_visible()
      await page.go_back(wait_until='load')
      await expect(page.get_by_role('heading',name='Tidak ada tiket yang cocok')).to_have_count(0)
      await page.get_by_role('navigation',name='Jenis tiket aktif').get_by_role('link',name='Truk',exact=False).click()
      await expect(page.locator('#root')).to_have_count(0)
      await page.get_by_role('navigation',name='Jenis tiket aktif').get_by_role('link',name='Partai kecil',exact=False).click()
      await expect(page.locator('#root .bingkai')).to_be_visible()
      await expect(page.locator('main')).not_to_contain_text('Memuat')
     else:
      await page.get_by_role('button',name='Filter periode',exact=False).click()
      await expect(page.get_by_label('Dari',exact=True)).to_be_visible()
      await page.get_by_role('navigation',name='Bagian laporan').get_by_role('link',name='Pemeriksaan',exact=False).click()
      await expect(page.locator('#root')).to_have_count(0)
      # Native tab uses morph navigation. Returned React page must mount once.
      await page.get_by_role('navigation',name='Bagian laporan').get_by_role('link',name='Rekap',exact=True).click()
      await expect(page.locator('#root .bingkai')).to_be_visible()
      await expect(page.locator('main')).not_to_contain_text('Memuat')
      await page.get_by_role('navigation',name='Bagian laporan').get_by_role('link',name='Pemantauan pihak',exact=True).click()
      await expect(page.locator('#root')).to_have_count(0)
      await page.go_back(wait_until='load')
      await expect(page.locator('#root .bingkai')).to_be_visible()
      await expect(page.locator('main')).not_to_contain_text('Memuat')
     # Theme uses the same device preference before and after a native tab.
     assert await page.evaluate("localStorage.getItem('pd.tema.timbang')")==theme
    # Ignore only known background diagnostic net messages, never page exceptions.
    assert not errors,errors
    assert not writes,writes
    (OUT/f"metadata-{width}-{theme}.json").write_text(json.dumps({"validated_metadata":metadata,"unexpected_writes":writes,"page_errors":errors},indent=2))
    await ctx.close()
   if MODE=='candidate':
    # Real role guard and wrong-company cookie; no row or source document leaked.
    for token,expected_status in [(security.buat_token_bersama(11,versi=1),403),(security._token.buat_token(security._kunci(),akun_id=12,versi=1,umur_detik=60,ekstra={security.TANDA_BERSAMA:1,'company_id':42,'ruang_id':os.environ['HMU_RUANG_DATA']}),401)]:
     ctx=await browser.new_context(service_workers='block')
     await ctx.add_cookies([{'name':security.NAMA_COOKIE,'value':token,'url':ORIGIN}])
     for path in ['/timbangan/api/v1/rekap','/timbangan/api/v1/rekap/konteks']:
      response=await ctx.request.get(ORIGIN+path)
      assert response.status==expected_status,(path,response.status,expected_status)
     if expected_status==403:
      page=await ctx.new_page();await page.goto(ORIGIN+'/timbangan/tiket?tab=partai')
      await expect(page.locator('#menu-timbang .bawah__nama')).to_have_text('Uji1')
      assert await page.locator('#menu-timbang a[href="/timbangan/laporan"]').count()==0
     await ctx.close()
   if MODE=='candidate'and os.environ.get('TF_SHELL_IMAGE_SMOKE')=='1':
    # main.tsx now chooses route-specific CSS. Cold Detail must retain the
    # released entry/stylesheet rather than inheriting the target-page theme.
    ctx=await browser.new_context(viewport={'width':1440,'height':900},service_workers='block')
    await ctx.add_cookies([{'name':security.NAMA_COOKIE,'value':security.buat_token_bersama(12,versi=1),'url':ORIGIN}])
    page=await ctx.new_page();response=await page.goto(ORIGIN+'/timbangan/transaksi/1')
    assert response and response.headers.get('x-teraflow-frontend')=='react-detail-v1'
    await expect(page.locator('.desktop-nav')).to_be_visible()
    await expect(page.locator('main')).to_contain_text('UJL-000')
    assert await page.locator('meta[name="teraflow-company"]').count()==0
    assert await page.locator('body').evaluate('(e)=>getComputedStyle(e).backgroundColor')=='rgb(245, 246, 240)'
    await page.screenshot(path=str(OUT/'detail-entry-unchanged.png'))
    await ctx.close()
  finally:await browser.close()
 (OUT/(MODE+'-browser.json')).write_text(json.dumps({'passed':True,'engine':engine+' Linux','mode':MODE,'profiles':profiles,'production':False,'physical_safari':False},indent=2)+'\n')
if __name__=='__main__':asyncio.run(main())
