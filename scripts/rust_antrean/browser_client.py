import asyncio,json,os,sys,ast
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests/timbangan'))
from profil_browser import konteks
async def main():
 root=Path(os.environ['UJI_RUST_OUT']);cfg=json.loads((root/'private/browser.json').read_text());out=[]
 backend=urlsplit(cfg['origin']);network={'online':True};sockets=set()
 tree=ast.parse((Path(__file__).parents[1]/'rust_acuan/browser_client.py').read_text())
 fn=next(n for n in next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='main').body if isinstance(n,ast.AsyncFunctionDef) and n.name=='forward')
 scope={'asyncio':asyncio,'backend':backend,'network':network,'sockets':sockets}
 exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'verified-loopback-proxy','exec'),scope)
 proxy=await asyncio.start_server(scope['forward'],'127.0.0.1',0);cfg['origin']='http://127.0.0.1:'+str(proxy.sockets[0].getsockname()[1])
 async with async_playwright() as p:
  browser=await getattr(p,sys.argv[1]).launch()
  try:
   for width in (320,390,1440):
    ctx=await browser.new_context(**konteks(p,width=width,height=900),service_workers='allow');await ctx.add_cookies([dict(name=cfg['cookie_name'],value=cfg['cookie'],url=cfg['origin'])]);page=await ctx.new_page();errors=[];requests=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url) if '/api/v1/antrean/partai' in r.url else None)
    async def ready(n=20,number=None):
     await page.wait_for_function('(p)=>document.querySelectorAll(".ticket").length===p.n&&(!p.number||document.querySelector("[data-ticket-results]")?.dataset.page===String(p.number))',arg={'n':n,'number':number})
    async def layout():
     assert await page.evaluate('document.documentElement.scrollWidth<=window.innerWidth'),('overflow',width)
     assert not await page.locator('form[method="post"]').count(),'React queue must not add business writer'
    # Direct standalone entry must not create an offline browser database.
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=partai',wait_until='domcontentloaded');await ready()
    assert not await page.evaluate("async()=> (await indexedDB.databases()).some(d=>d.name==='timbangan-luring-v2')")
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=truk',wait_until='domcontentloaded')
    import time
    entry_start=time.perf_counter()
    async with page.expect_response(lambda r:'/timbangan/tiket?tab=partai' in r.url and r.request.resource_type=='document') as opened:
     await page.get_by_role('link',name='Partai kecil',exact=False).first.click()
    response=await opened.value;document_ms=(time.perf_counter()-entry_start)*1000;assert response.headers.get('x-teraflow-frontend')=='react-antrean-v1'
    await ready();data_ms=(time.perf_counter()-entry_start)*1000;await layout();assert len(requests)>=1 and all('batas=20' in u for u in requests)
    initial=await page.locator('.ticket').evaluate_all('xs=>xs.map(x=>x.id)');assert len(set(initial))==20
    if width<768:
     # Mobile WebKit has no mouse wheel. Scroll the real browser viewport;
     # do not synthesize scroll/IntersectionObserver events or append rows.
     await page.evaluate('window.scrollTo({top:document.documentElement.scrollHeight,behavior:"instant"})')
     await page.wait_for_function('window.scrollY>0');await ready(40)
     ids=await page.locator('.ticket').evaluate_all('xs=>xs.map(x=>x.id)');assert len(set(ids))==40 and ids[:20]==initial
     selected=page.locator('.ticket').nth(25)
    else:
     # Hold page two to prove old page-one links are gone after URL change.
     next_hold=asyncio.Event();next_arrived=asyncio.Event()
     async def hold_next(route):next_arrived.set();await next_hold.wait();await route.continue_()
     await page.route('**/api/v1/antrean/partai?**halaman=2*',hold_next)
     await page.get_by_role('button',name='Berikutnya',exact=True).click();await page.wait_for_url('**halaman=2');await asyncio.wait_for(next_arrived.wait(),5)
     assert not await page.locator('.ticket').count(),'previous page must not remain clickable during navigation'
     assert await page.get_by_text('Memuat partai kecil…',exact=True).is_visible()
     next_hold.set();await ready(number=2);await page.unroute('**/api/v1/antrean/partai?**halaman=2*',hold_next);selected=page.locator('.ticket').nth(5)
    selected_id=await selected.get_attribute('id');await selected.click();await page.wait_for_url('**/partai/**');assert 'kembali=' in page.url
    await page.go_back(wait_until='domcontentloaded');await page.wait_for_selector('#'+selected_id);await layout()
    await page.locator('#'+selected_id).click();await page.wait_for_url('**/partai/**')
    back=page.get_by_role('link',name='Kembali' if width<768 else 'Kembali ke Tiket Aktif',exact=True)
    assert 'halaman=2' in await back.get_attribute('href') and ('posisi='+selected_id.split('-')[-1]) in await back.get_attribute('href')
    await back.click();await page.wait_for_selector('#'+selected_id);await layout()
    await page.reload(wait_until='domcontentloaded');await page.wait_for_selector('.ticket');await layout()
    await page.get_by_label('Cari kode atau pihak').fill('PARTAI-tf_a-0084')
    async with page.expect_response(lambda r:'/api/v1/antrean/partai' in r.url and '0084' in r.url) as searched:
     await page.get_by_role('button',name='Cari',exact=True).click()
    sr=await searched.value;assert sr.status==200 and sr.headers.get('x-teraflow-antrean-reader')=='native'
    await ready(1);assert '0084' in await page.locator('.ticket').inner_text()
    await page.get_by_role('button',name='Hapus filter',exact=True).click();await ready()
    await page.get_by_label('Ditampilkan').select_option('10');await ready(10);assert 'batas=10' in page.url
    await page.get_by_label('Ditampilkan').select_option('20');await ready()
    # Failed read is not zero. Retry targets the same filter/page.
    failed={'once':True}
    async def failing(route):
     if failed['once']:
      failed['once']=False
      await route.fulfill(status=503,content_type='application/json',body=json.dumps({'message':'Gagal baca sintetis'}))
     else:await route.continue_()
    await page.route('**/api/v1/antrean/partai?**',failing)
    await page.get_by_label('Cari kode atau pihak').fill('retry-fixture-no-result');await page.get_by_role('button',name='Cari',exact=True).click()
    await page.get_by_text('Gagal baca sintetis',exact=True).wait_for();assert not await page.get_by_text('Tidak ada tiket yang cocok',exact=True).count()
    await page.get_by_role('button',name='Coba lagi',exact=True).click();await page.get_by_text('Tidak ada tiket yang cocok',exact=True).wait_for()
    await page.unroute('**/api/v1/antrean/partai?**',failing)
    await page.get_by_role('button',name='Hapus filter',exact=True).click();await ready()
    await page.screenshot(path=str(root/'evidence'/f'antrean-{sys.argv[1]}-{width}.png'),full_page=True)
    await page.get_by_role('button',name='Gunakan tema gelap').click();await layout();await page.screenshot(path=str(root/'evidence'/f'antrean-dark-{sys.argv[1]}-{width}.png'),full_page=True)
    await page.get_by_role('button',name='Gunakan tema terang').click()
    # Skeleton is present before a deliberately delayed API page.
    hold=asyncio.Event();arrived=asyncio.Event()
    async def delayed(route):arrived.set();await hold.wait();await route.continue_()
    await page.route('**/api/v1/antrean/partai?**',delayed)
    await page.reload(wait_until='domcontentloaded');await asyncio.wait_for(arrived.wait(),5)
    assert await page.get_by_role('heading',name='Tiket Aktif',exact=True).is_visible();assert await page.get_by_text('Memuat partai kecil…',exact=True).is_visible()
    hold.set();await ready();await page.unroute('**/api/v1/antrean/partai?**',delayed)
    # Existing worker does not cache JSON or operational queue HTML.
    await page.wait_for_function('navigator.serviceWorker.controller')
    cached=await page.evaluate("async()=>{let out=[];for(const k of await caches.keys()){for(const r of await (await caches.open(k)).keys())out.push(r.url)}return out}")
    assert not any('/api/v1/antrean/' in u or '/tiket?' in u for u in cached)
    network['online']=False
    for sock in list(sockets):sock.close()
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=partai&offline=1',wait_until='domcontentloaded')
    assert not await page.locator('.ticket').count()
    network['online']=True
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=partai',wait_until='domcontentloaded');await ready()
    # A genuine Native draft remains Native-owned and visible. No form submit.
    await page.goto(cfg['origin']+'/timbangan/partai/GABAH_BASAH/baru',wait_until='domcontentloaded')
    await page.wait_for_function('window.timbanganLuring?.siap()')
    await page.locator('[name=berat_kg]').fill('125,25');await page.locator('#tambah-berat').click();await page.locator('[name=berat_kg]').nth(1).fill('84,75');await page.locator('[name=jumlah_karung]').fill('5')
    await page.wait_for_function("async()=> (await window.timbanganLuring.draf()).some(d=>d.data.some(p=>p[1]==='84,75'))")
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=partai',wait_until='domcontentloaded')
    await page.wait_for_url('**mode=native');await page.locator('[data-draf-id]').first.wait_for()
    await page.get_by_role('link',name='Pulihkan draf',exact=False).first.click();await page.wait_for_function("document.querySelectorAll('[name=berat_kg]').length===2")
    assert await page.locator('[name=berat_kg]').nth(1).input_value()=='84,75'
    # Cleanup only this synthetic browser draft through its existing Native UI.
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=partai&mode=native',wait_until='domcontentloaded');await page.locator('[data-hapus-draf]').first.click();await page.locator('[data-draf-ya]').click()
    await page.wait_for_function('async()=> (await window.timbanganLuring.draf()).length===0')
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=partai',wait_until='domcontentloaded');await ready()
    await ctx.clear_cookies();await page.reload(wait_until='domcontentloaded');assert '/masuk' in page.url
    assert not errors,errors
    out.append(dict(width=width,engine=sys.argv[1],scroll_batches=width<768,desktop_pages=width>=768,api_limit=True,search_fallback=True,back_refresh=True,retry=True,shell_before_data=True,offline_no_ticket_cache=True,light_dark=True,expired_no_data=True,native_draft_fallback_restore=True,standalone_no_idb_creation=True,click_to_document_ms_one_sample=round(document_ms,3),click_to_data_ms_one_sample=round(data_ms,3),timing_limit="single browser observation, not p95",scroll_input="browser viewport scroll; not physical touch/Safari device",pageerrors=errors))
    (root/'evidence'/('antrean-browser-progress-'+sys.argv[1]+'.json')).write_text(json.dumps(out,indent=2))
    await ctx.close()
  except Exception:
   if not page.is_closed():
    (root/'evidence'/('antrean-browser-failure-'+sys.argv[1]+'.html')).write_text(await page.content())
    await page.screenshot(path=str(root/'evidence'/('antrean-browser-failure-'+sys.argv[1]+'.png')),full_page=True)
   raise
  finally:
   await browser.close();proxy.close();await proxy.wait_closed()
   for sock in list(sockets):sock.close()
 (root/'evidence'/('antrean-browser-'+sys.argv[1]+'.json')).write_text(json.dumps(out,indent=2));print(sys.argv[1],len(out),'React operator browser profiles PASS',flush=True)
asyncio.run(main())
