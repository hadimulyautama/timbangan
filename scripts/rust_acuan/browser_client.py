import asyncio,json,os,sys
from pathlib import Path
from playwright.async_api import async_playwright
async def main():
 root=Path(os.environ['UJI_RUST_OUT']);cfg=json.loads((root/'private/browser.json').read_text());out=[]
 # Putuskan koneksi ke server melalui proxy loopback sungguhan. API offline
 # WebKit lama menghasilkan internal error; kegagalan browser tidak disaring.
 from urllib.parse import urlsplit
 backend=urlsplit(cfg['origin']);network={'online':True};sockets=set()
 async def forward(reader,writer):
  sockets.add(writer);up=None
  try:
   if not network['online']:return
   remote,up=await asyncio.open_connection(backend.hostname,backend.port);sockets.add(up)
   async def pump(src,dst):
    while network['online']:
     block=await src.read(65536)
     if not block:return
     dst.write(block);await dst.drain()
   tasks=[asyncio.create_task(pump(reader,up)),asyncio.create_task(pump(remote,writer))]
   try:await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
   finally:
    for task in tasks:task.cancel()
    await asyncio.gather(*tasks,return_exceptions=True)
  except (OSError,ConnectionError):pass
  finally:
   for item in (up,writer):
    if item:item.close();sockets.discard(item)
 proxy=await asyncio.start_server(forward,'127.0.0.1',0)
 cfg['origin']='http://127.0.0.1:'+str(proxy.sockets[0].getsockname()[1])
 async with async_playwright() as p:
  browser=await getattr(p,sys.argv[1]).launch()
  try:
   for width in (320,390,1440):
    context=await browser.new_context(viewport=dict(width=width,height=900));await context.add_cookies([dict(name=cfg['cookie_name'],value=cfg['cookie'],url=cfg['origin'])]);page=await context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    await page.goto(cfg['origin']+'/timbangan/transaksi',wait_until='domcontentloaded')
    await page.wait_for_function("JSON.parse(localStorage.getItem('timbangan-acuan')||'null')?.daftar?.length===4")
    data=await page.evaluate("async()=>{let r=await fetch('/timbangan/acuan');return {reader:r.headers.get('X-TeraFlow-Acuan-Reader'),body:await r.json()}}")
    assert data['reader']=='laravel-rust'
    await page.goto(cfg['origin']+'/timbangan/luring',wait_until='domcontentloaded');await page.locator('[data-acuan] li').first.wait_for();assert await page.locator('[data-acuan] h3').count()>=3
    await page.reload(wait_until='domcontentloaded');assert await page.locator('[data-acuan] li').count()>1000
    await page.go_back(wait_until='domcontentloaded')
    await page.wait_for_function("navigator.serviceWorker.controller && caches.match('/timbangan/luring').then(Boolean)")
    network['online']=False
    for sock in list(sockets):sock.close()
    await page.goto(cfg['origin']+'/timbangan/transaksi?offline=1',wait_until='domcontentloaded')
    await page.locator('[data-acuan] li').first.wait_for()
    assert await page.locator('[data-acuan] li').count()>1000
    network['online']=True
    await page.goto(cfg['origin']+'/timbangan/transaksi',wait_until='domcontentloaded')
    assert not errors,errors
    out.append(dict(width=width,reader=data['reader'],offline_reference_rendered=True,actual_offline_fallback=True,reconnected=True,refresh_back=True));await context.close()
  finally:
   await browser.close();proxy.close();await proxy.wait_closed()
 (root/'evidence'/('acuan-browser-'+sys.argv[1]+'.json')).write_text(json.dumps(out,indent=2));print(sys.argv[1],'3 profiles PASS')
asyncio.run(main())
