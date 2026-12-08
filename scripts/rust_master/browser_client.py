import asyncio,json,os,sys,ast
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests/timbangan'))
from profil_browser import konteks
async def main():
 root=Path(os.environ['UJI_RUST_OUT']);cfg=json.loads((root/'private/browser.json').read_text());out=[]
 # Reuse the previously verified TCP half-close proxy from the native Acuan
 # fixture, retaining its implementation and transport regression unchanged.
 backend=urlsplit(cfg['origin']);network={'online':True};sockets=set()
 tree=ast.parse((Path(__file__).parents[1]/'rust_acuan/browser_client.py').read_text())
 fn=next(n for n in next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='main').body if isinstance(n,ast.AsyncFunctionDef) and n.name=='forward')
 scope={'asyncio':asyncio,'backend':backend,'network':network,'sockets':sockets}
 exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'verified-tcp-proxy','exec'),scope)
 proxy=await asyncio.start_server(scope['forward'],'127.0.0.1',0);cfg['origin']='http://127.0.0.1:'+str(proxy.sockets[0].getsockname()[1])
 async with async_playwright() as p:
  browser=await getattr(p,sys.argv[1]).launch()
  try:
   for width in (320,390,1440):
    # Profil TeraFlow existing mengikuti preferensi aksesibilitas asli.
    # Back lintas dokumen Chromium headless dapat menghasilkan AbortError
    # native; jangan menelan error atau mengubah CSS produk untuk tes ini.
    context=await browser.new_context(**konteks(p,width=width,height=900),service_workers='allow');await context.add_cookies([dict(name=cfg['cookie_name'],value=cfg['cookie'],url=cfg['origin'])]);page=await context.new_page();errors=[];events=[]
    phase={'name':'initial'}
    page.on('pageerror',lambda e:errors.append(dict(message=str(e),name=e.name,stack=e.stack,phase=phase['name'])))
    page.on('requestfailed',lambda r:events.append(dict(url=r.url,failure=r.failure)))
    page.on('response',lambda r:events.append(dict(url=r.url,status=r.status)) if r.status>=400 else None)
    async def settled():
     # Ikuti siklus dokumen/transisi asli sebelum navigasi tes berikutnya.
     # Jangan mematikan animasi atau menyaring error aktif. Pulse indikator
     # perangkat yang tak berhingga bukan transisi halaman yang ditunggu.
     await page.wait_for_load_state('load')
     await page.wait_for_function("() => !document.getAnimations().some(a => {let t=a.effect?.getComputedTiming(); return t && Number.isFinite(t.endTime) && (a.playState==='running' || a.pending)})")
     await page.evaluate("() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
    async def open_page(path,reader='laravel-rust'):
     phase['name']='open '+path+' '+reader
     response=await page.goto(cfg['origin']+path,wait_until='domcontentloaded')
     assert response and response.status==200 and response.headers.get('x-teraflow-master-reader')==reader,(path,response.status if response else None)
     await settled()
     return response
    await open_page('/timbangan/')
    await page.wait_for_function("JSON.parse(localStorage.getItem('timbangan-acuan')||'null')?.daftar?.length===4")
    entry=page.locator('a[href="/timbangan/timbang/GABAH_KERING"]').first
    if not await entry.is_visible():await entry.locator('xpath=ancestor::details[1]').locator('summary').first.click()
    async with page.expect_response(lambda r:urlsplit(r.url).path=='/timbangan/timbang/GABAH_KERING' and r.request.method=='GET') as loaded:await entry.click()
    assert (await loaded.value).headers.get('x-teraflow-master-reader')=='laravel-rust'
    await page.wait_for_url('**/timbang/GABAH_KERING')
    await settled()
    field=page.locator('[name=tara_per_karung_kg]')
    assert abs(float((await field.input_value()).replace(',','.'))-.3333)<1e-12
    await page.screenshot(path=str(root/'evidence'/f'master-timbang-{sys.argv[1]}-{width}.png'),full_page=True)
    phase['name']='Back';await page.go_back(wait_until='domcontentloaded');await page.wait_for_url('**/timbangan/');await settled()
    response=await open_page('/timbangan/pilih/MASUK');links=await page.locator('a.pilihan[href*="/timbang/"]').evaluate_all('xs=>xs.map(x=>[x.getAttribute("href"),x.innerText])')
    assert any('GABAH_KERING' in x[0] for x in links)
    await page.request.get(cfg['origin']+'/__fixture/native');await open_page('/timbangan/pilih/MASUK','native')
    assert links==await page.locator('a.pilihan[href*="/timbang/"]').evaluate_all('xs=>xs.map(x=>[x.getAttribute("href"),x.innerText])')
    await page.request.get(cfg['origin']+'/__fixture/rust');await open_page('/timbangan/pilih/MASUK')
    phase['name']='refresh';refresh=await page.reload(wait_until='domcontentloaded');assert refresh.headers.get('x-teraflow-master-reader')=='laravel-rust';await settled()
    await open_page('/timbangan/jasa/GABAH_KERING');assert abs(float((await page.locator('[name=tara_per_karung_kg]').input_value()).replace(',','.'))-.3333)<1e-12
    await open_page('/timbangan/partai/GABAH_KERING/baru');await page.locator('form[data-simpan-luring] input[name=kunci]').wait_for(state='attached')
    # Existing safe PWA fallback retains references, never fabricates live rules.
    await page.wait_for_function("navigator.serviceWorker.controller && caches.match('/timbangan/luring').then(Boolean)")
    phase['name']='offline readiness'
    reference=await page.evaluate("async()=>{let r=await fetch('/timbangan/acuan'); return {status:r.status,reader:r.headers.get('X-TeraFlow-Acuan-Reader'),groups:(await r.json()).daftar.length}}")
    assert reference==dict(status=200,reader='laravel-rust',groups=4)
    await settled();phase['name']='offline navigation'
    network['online']=False
    for sock in list(sockets):sock.close()
    await page.goto(cfg['origin']+'/timbangan/pilih/MASUK?offline=1',wait_until='domcontentloaded')
    await page.locator('[data-acuan] li').first.wait_for()
    await settled()
    network['online']=True;await open_page('/timbangan/pilih/MASUK')
    assert not errors,errors
    out.append(dict(width=width,role=cfg['role'],screens=5,actual_home_click=True,tara_exact=True,choices_native_equal=True,fallback_recovered=True,refresh_back=True,worker_offline_safe=True,no_submit=True,reduced_motion='reduce',profile='existing tests/timbangan/profil_browser.py',pageerrors=errors));await context.close()
  except Exception:
   if not page.is_closed():
    (root/'evidence'/('master-browser-failure-'+sys.argv[1]+'.html')).write_text(await page.content())
    (root/'evidence'/('master-browser-events-'+sys.argv[1]+'.json')).write_text(json.dumps(dict(errors=errors,events=events),indent=2))
    await page.screenshot(path=str(root/'evidence'/('master-browser-failure-'+sys.argv[1]+'.png')),full_page=True)
   raise
  finally:
   await browser.close();proxy.close();await proxy.wait_closed()
   for s in list(sockets):s.close()
 (root/'evidence'/('master-browser-'+sys.argv[1]+'.json')).write_text(json.dumps(out,indent=2));print(sys.argv[1],len(out),'master five-screen operator profiles PASS',flush=True)
asyncio.run(main())
