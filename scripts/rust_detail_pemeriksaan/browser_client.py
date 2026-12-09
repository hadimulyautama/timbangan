import asyncio,json,os,sys,ast,time
from pathlib import Path
from urllib.parse import urlsplit,quote
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests/timbangan'))
from profil_browser import konteks
async def main():
 root=Path(os.environ['UJI_RUST_OUT']);cfg=json.loads((root/'private/pemeriksaan-browser.json').read_text());out=[]
 backend=urlsplit(cfg['origin']);network={'online':True};sockets=set()
 tree=ast.parse((Path(__file__).parents[1]/'rust_acuan/browser_client.py').read_text())
 fn=next(n for n in next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='main').body if isinstance(n,ast.AsyncFunctionDef) and n.name=='forward')
 scope={'asyncio':asyncio,'backend':backend,'network':network,'sockets':sockets};exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'verified-loopback-proxy','exec'),scope)
 proxy=await asyncio.start_server(scope['forward'],'127.0.0.1',0);cfg['origin']='http://127.0.0.1:'+str(proxy.sockets[0].getsockname()[1])
 async with async_playwright() as p:
  browser=await getattr(p,sys.argv[1]).launch()
  try:
   for width in (320,390,1440):
    ctx=await browser.new_context(**konteks(p,width=width,height=900),service_workers='allow');await ctx.add_cookies([dict(name=cfg['cookie_name'],value=cfg['cookie'],url=cfg['origin'])]);page=await ctx.new_page();errors=[];writes=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:writes.append(r.url) if r.method not in ('GET','HEAD') and not r.url.endswith('/monitoring/aktivitas') else None)
    async def control(name):assert (await page.request.get(cfg['origin']+'/__fixture/'+name)).status==204
    async def ready():await page.wait_for_selector('[data-detail-ticket]')
    async def layout():
     assert await page.evaluate('document.documentElement.scrollWidth<=window.innerWidth'),('overflow',width)
     assert not await page.locator('form[method="post"]').count()
    ident=cfg['ids']['closed'];back='/timbangan/transaksi?arah=BEBAS&cari=EXAM-tf_a-&per_halaman=10&hal=1'
    await page.goto(cfg['origin']+back,wait_until='domcontentloaded');await page.locator('.rh-item').first.wait_for()
    await control('delay');t0=time.perf_counter();await page.get_by_role('link',name='Detail EXAM-tf_a-closed',exact=True).click()
    await page.get_by_role('heading',name='Detail Tiket',exact=True).wait_for();shell_ms=(time.perf_counter()-t0)*1000
    assert not await page.locator('[data-detail-pemeriksaan]').count(),'Delayed data must follow shell'
    await page.wait_for_selector('[data-detail-pemeriksaan]');data_ms=(time.perf_counter()-t0)*1000;await layout()
    assert 'Perlu tindak lanjut manajemen' in await page.locator('#pemeriksaan').inner_text()
    origin_back=await page.get_by_role('link',name='Kembali',exact=True).get_attribute('href')
    assert 'cari=EXAM-tf_a-' in origin_back and 'per_halaman=10' in origin_back and origin_back.endswith('#rh-tiket-'+str(ident)),origin_back
    assert 'PRIVATE-STEP-ONLY' not in await page.locator('body').inner_text()
    assert not await page.locator('main script').count() and not await page.get_by_role('button',name='Tutup pemeriksaan',exact=True).count()
    await page.get_by_role('link',name='Lihat lembar pemeriksaan lama',exact=True).click();await page.wait_for_url('**mode=native**')
    assert 'Temuan <script>fixture-only</script>' in await page.locator('body').inner_text()
    await page.go_back(wait_until='domcontentloaded');await page.wait_for_selector('[data-detail-pemeriksaan]')
    await page.get_by_role('link',name='Kembali',exact=True).click();await page.locator('.rh-item').first.wait_for()
    assert 'cari=EXAM-tf_a-' in page.url and 'per_halaman=10' in page.url
    await page.goto(cfg['origin']+f'/timbangan/transaksi/{ident}?kembali='+quote(back,safe='')+'#pemeriksaan',wait_until='domcontentloaded');await page.wait_for_selector('[data-detail-pemeriksaan]')
    await page.wait_for_function("document.querySelector('#pemeriksaan').getBoundingClientRect().top < window.innerHeight && document.activeElement?.id==='pemeriksaan'")
    await page.screenshot(path=str(root/'evidence'/f'pemeriksaan-closed-{sys.argv[1]}-{width}.png'),full_page=True)
    await control('fail');await page.reload(wait_until='domcontentloaded');await page.get_by_text('Jaringan fixture terputus',exact=True).wait_for()
    assert not await page.locator('[data-detail-ticket]').count();await page.get_by_role('button',name='Coba lagi',exact=True).click();await page.wait_for_selector('[data-detail-pemeriksaan]')
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['nulls']}",wait_until='domcontentloaded');await page.wait_for_selector('[data-detail-pemeriksaan]');assert 'Catatan resolusi belum tercatat.' in await page.locator('#pemeriksaan').inner_text();await layout()
    for name in ('open','duplicate','masuk','shipping','integrated'):
     await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids'][name]}",wait_until='domcontentloaded');await page.wait_for_url('**mode=native**')
     assert not await page.locator('[data-detail-ticket]').count()
     if name=='open':assert 'Menunggu Admin menutup pemeriksaan ini.' in await page.locator('body').inner_text() and not await page.locator('[data-tutup-pemeriksaan]').count()
    # The existing Admin form is reachable, untouched and never submitted.
    admin=await browser.new_context(**konteks(p,width=width,height=900),service_workers='allow');await admin.add_cookies([dict(name=cfg['cookie_name'],value=cfg['admin_cookie'],url=cfg['origin'])]);admin_page=await admin.new_page()
    await admin_page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['open']}",wait_until='domcontentloaded');await admin_page.wait_for_url('**mode=native**');assert await admin_page.locator('form[data-tutup-pemeriksaan]').count()==1;await admin.close()
    await ctx.clear_cookies();await page.goto(cfg['origin']+f'/timbangan/transaksi/{ident}',wait_until='domcontentloaded');assert '/masuk' in page.url
    assert not errors,errors;assert not writes,writes
    out.append(dict(width=width,shell_ms_one_sample=shell_ms,data_ms_delayed_one_sample=data_ms,back_reload=True,hash_link=True,retry=True,closed_read_only=True,internal_steps_not_published=True,admin_form_preserved=True,no_writes=True,overflow=False,expired_no_data=True))
    await ctx.close()
  except Exception:
   if 'page' in locals():
    await page.screenshot(path=str(root/'evidence'/('pemeriksaan-failure-'+sys.argv[1]+'.png')),full_page=True)
    (root/'evidence'/('pemeriksaan-failure-'+sys.argv[1]+'.html')).write_text(await page.content())
    (root/'evidence'/('pemeriksaan-failure-'+sys.argv[1]+'.json')).write_text(json.dumps(dict(width=width,url=page.url,pageerrors=errors,writes=writes)))
   raise
  finally:await browser.close()
 for s in list(sockets):s.close()
 proxy.close();await proxy.wait_closed();(root/'evidence'/('pemeriksaan-browser-'+sys.argv[1]+'.json')).write_text(json.dumps(dict(profiles=out,physical_safari=False),indent=2));print(sys.argv[1],len(out),'detail browser profiles PASS',flush=True)
asyncio.run(main())
