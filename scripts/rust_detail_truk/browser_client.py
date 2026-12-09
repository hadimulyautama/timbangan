import asyncio,json,os,sys,ast,time
from pathlib import Path
from urllib.parse import urlsplit,quote
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests/timbangan'))
from profil_browser import konteks
async def main():
 root=Path(os.environ['UJI_RUST_OUT']);cfg=json.loads((root/'private/truk-browser.json').read_text());out=[]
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
    ident=cfg['ids']['open'];back='/timbangan/transaksi?arah=BEBAS&per_halaman=50&hal=2&cari=TRUK&posisi='+str(ident)
    # Real reader entry: filtered Native/Rust Riwayat -> same ticket Detail URL.
    await page.goto(cfg['origin']+'/timbangan/transaksi?arah=BEBAS&cari=TRUK-tf_a-&per_halaman=10&hal=2',wait_until='domcontentloaded')
    await page.locator('.rh-item').first.wait_for();await control('delay');t0=time.perf_counter()
    await page.get_by_role('link',name='Detail TRUK-tf_a-open',exact=True).click()
    await page.get_by_role('heading',name='Detail Tiket',exact=True).wait_for();shell_ms=(time.perf_counter()-t0)*1000
    assert not await page.locator('[data-detail-ticket]').count(),'Detail data must follow the shell while API is delayed'
    await ready();data_ms=(time.perf_counter()-t0)*1000;await layout()
    assert '15.000,13 kg' in await page.locator('main').inner_text() and 'Berat sementara' not in await page.locator('main').inner_text()
    assert not await page.locator('main script').count()
    assert 'hal=2' in await page.get_by_role('link',name='Kembali',exact=True).get_attribute('href')
    # Native continuation remains a genuine old form with its original POST.
    await page.get_by_role('link',name='Lanjutkan timbang kedua',exact=True).click();await page.wait_for_url('**/tiket/**');assert await page.locator('form[data-simpan-luring]').count()==1
    native_back=page.locator('a.pd-back-mobile:visible,a.pd-desktop-back:visible')
    assert 'hal=2' in await native_back.get_attribute('href') and 'per_halaman=10' in await native_back.get_attribute('href')
    await native_back.click();await page.locator('.rh-item').first.wait_for()
    await page.go_back(wait_until='domcontentloaded');await page.wait_for_url('**/tiket/**')
    await page.go_back(wait_until='domcontentloaded');await ready();await layout()
    await page.get_by_role('link',name='Kembali',exact=True).click();await page.locator('.rh-item').first.wait_for()
    assert 'hal=2' in page.url and 'per_halaman=10' in page.url and 'TRUK-tf_a-' in page.url
    assert await page.locator('.rh-item').count()==2
    # Direct URL, reload and exact old actions stay available.
    await page.goto(cfg['origin']+f'/timbangan/transaksi/{ident}?kembali='+quote(back,safe=''),wait_until='domcontentloaded');await ready();await page.reload(wait_until='domcontentloaded');await ready();await layout()
    await control('fail');await page.reload(wait_until='domcontentloaded');await page.get_by_text('Jaringan fixture terputus',exact=True).wait_for()
    assert not await page.locator('[data-detail-ticket]').count();await page.get_by_role('button',name='Coba lagi',exact=True).click();await ready()
    await page.screenshot(path=str(root/'evidence'/f'truk-open-{sys.argv[1]}-{width}.png'),full_page=True)
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['finished']}",wait_until='domcontentloaded');await ready();await layout()
    await page.screenshot(path=str(root/'evidence'/f'truk-finished-{sys.argv[1]}-{width}.png'),full_page=True)
    await page.get_by_role('link',name='Cetak dan bagikan',exact=True).click();await page.wait_for_url('**mode=native**')
    assert await page.locator('[data-cetak-langsung]').count()==1
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['single']}",wait_until='domcontentloaded');await ready();await layout()
    assert await page.locator('.detail-table tbody tr').count()==1
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['small']}",wait_until='domcontentloaded');await ready();assert '0,01 kg' in await page.locator('main').inner_text()
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['open-saved']}",wait_until='domcontentloaded');await ready();assert await page.locator('.detail-table tbody tr').count()==2
    assert not await page.get_by_text('Perhitungan tersimpan',exact=True).count()
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['many-cargo']}",wait_until='domcontentloaded');await ready();assert await page.locator('.detail-cargo').count()==2
    # Complex details use the whole Native page, not a partial React record.
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['inspection']}",wait_until='domcontentloaded');await page.wait_for_url('**mode=native**');assert not await page.locator('[data-detail-ticket]').count()
    await page.goto(cfg['origin']+f"/timbangan/transaksi/{cfg['ids']['masuk']}",wait_until='domcontentloaded');await page.wait_for_url('**mode=native**')
    assert await page.locator('[data-detail-masuk]').count()==1,'Receiving/QC information must stay on whole Native page'
    # Create only a disposable Native browser draft via its actual form, never
    # a database/browser payload in production. React must leave it untouched.
    await page.goto(cfg['origin']+'/timbangan/partai/GABAH_BASAH/baru',wait_until='domcontentloaded')
    await page.wait_for_function('window.timbanganLuring?.siap()')
    await page.locator('[name=berat_kg]').fill('84,75');await page.locator('[name=jumlah_karung]').fill('2')
    await page.wait_for_function("async()=> (await window.timbanganLuring.draf()).some(d=>d.data.some(p=>p[1]==='84,75'))")
    draft=await page.evaluate('async()=>JSON.stringify(await window.timbanganLuring.draf())')
    await page.goto(cfg['origin']+f'/timbangan/transaksi/{ident}',wait_until='domcontentloaded');await page.wait_for_url('**mode=native**')
    await page.wait_for_function('window.timbanganLuring?.siap()')
    assert draft==await page.evaluate('async()=>JSON.stringify(await window.timbanganLuring.draf())')
    await page.goto(cfg['origin']+'/timbangan/tiket?tab=partai&mode=native',wait_until='domcontentloaded')
    await page.get_by_role('link',name='Pulihkan draf',exact=False).first.click()
    await page.get_by_text('Isian dipulihkan dari perangkat.',exact=True).wait_for()
    await page.wait_for_function("document.querySelector('[name=berat_kg]')?.value==='84,75'")
    assert await page.locator('[name=berat_kg]').first.input_value()=='84,75'
    await ctx.clear_cookies();await page.reload(wait_until='domcontentloaded');assert '/masuk' in page.url
    assert not errors,errors;assert not writes,writes
    out.append(dict(width=width,shell_ms_one_sample=shell_ms,data_ms_delayed_one_sample=data_ms,back_reload=True,retry=True,native_editor=True,no_writes=True,overflow=False,single_and_small=True,native_draft_preserved_and_restored=True,expired_no_data=True))
    await ctx.close()
  except Exception:
   if 'page' in locals():
    await page.screenshot(path=str(root/'evidence'/('truk-failure-'+sys.argv[1]+'.png')),full_page=True)
    (root/'evidence'/('truk-failure-'+sys.argv[1]+'.html')).write_text(await page.content())
    (root/'evidence'/('truk-failure-'+sys.argv[1]+'.json')).write_text(json.dumps(dict(width=width,url=page.url,pageerrors=errors,writes=writes)))
   raise
  finally:await browser.close()
 for s in list(sockets):s.close()
 proxy.close();await proxy.wait_closed();(root/'evidence'/('truk-browser-'+sys.argv[1]+'.json')).write_text(json.dumps(dict(profiles=out,physical_safari=False),indent=2));print(sys.argv[1],len(out),'detail browser profiles PASS',flush=True)
asyncio.run(main())
