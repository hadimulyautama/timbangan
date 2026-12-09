import asyncio,json,sys,os,re
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from playwright.async_api import async_playwright

async def main():
    manifest,output,kind=sys.argv[1:];f=json.loads(Path(manifest).read_text());root=Path(output);cases=[]
    async with async_playwright() as p:
        browser=await getattr(p,kind).launch()
        try:
            for width in (320,390,1440):
                if os.environ.get('UJI_REKAP_BROWSER_WIDTH') and str(width)!=os.environ['UJI_REKAP_BROWSER_WIDTH']:continue
                for role in (2,3):
                    if os.environ.get('UJI_REKAP_BROWSER_ROLE') and str(role)!=os.environ['UJI_REKAP_BROWSER_ROLE']:continue
                    fault_case=width==390 and role==2
                    # A service worker can own fetches that page.route cannot
                    # intercept. Isolate only the controlled network-fault
                    # case; all other profiles exercise the real PWA worker.
                    ctx=await browser.new_context(viewport={'width':width,'height':900},device_scale_factor=1,service_workers='block' if fault_case else 'allow')
                    try:
                        await ctx.add_cookies([{'name':'timbangan_sesi','value':f['cookies'][str(role)],'url':f['base'],'httpOnly':True,'sameSite':'Lax'}])
                        page=await ctx.new_page();errors=[];writes=[];requests=[];failed=[False]
                        if fault_case:await page.clock.install()
                        page.on('pageerror',lambda e:errors.append(str(e)))
                        page.on('request',lambda r:writes.append(r.url) if r.method not in ('GET','HEAD') else requests.append(r.url))
                        await page.goto(f['base']+'/timbangan/laporan',wait_until='domcontentloaded')
                        await page.get_by_text('1.250,00 kg',exact=True).wait_for(state='visible',timeout=15000)
                        await page.locator('.rekap-records article').first.wait_for(state='visible')
                        assert await page.locator('.rekap-records article').count()==20
                        assert await page.get_by_text('3 lembar pemeriksaan masih terbuka',exact=True).is_visible()
                        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(kind,width,'overflow')
                        assert await page.get_by_role('link',name='Unduh CSV').get_attribute('href')
                        if width==1440:
                            await page.get_by_label('Ditampilkan',exact=True).select_option('10')
                            await page.wait_for_function("new URL(location.href).searchParams.get('batas')==='10'")
                            await page.get_by_role('button',name='Berikutnya',exact=True).click()
                            await page.wait_for_function("new URL(location.href).searchParams.get('halaman')==='2'")
                            await page.get_by_text('Halaman 2 dari 6',exact=True).wait_for(state='visible')
                        else:
                            # One failed next group recovers without losing current cards.
                            if width==390 and role==2:
                                async def next_page(route):
                                    if 'halaman=2' in route.request.url and not failed[0]:
                                        failed[0]=True;await route.fulfill(status=503,content_type='application/json',body=json.dumps({'code':'READ_UNAVAILABLE','message':'Fixture berikutnya belum tersedia.'}))
                                    else:await route.continue_()
                                await page.route(re.compile(r'/timbangan/api/v1/rekap/selisih\?'),next_page)
                            await page.locator('.list-footer').scroll_into_view_if_needed()
                            if width==390 and role==2:
                                await page.get_by_text('Fixture berikutnya belum tersedia.',exact=True).wait_for(state='visible')
                                assert await page.locator('.rekap-records article').count()==20
                                await page.get_by_role('button',name='Coba lagi',exact=True).click()
                                assert failed[0],'HTTP503 injection did not reach the page'
                            await page.wait_for_function("document.querySelectorAll('.rekap-records article').length>=40",timeout=15000)
                            ids=await page.locator('.rekap-records article').evaluate_all('(rows)=>rows.map(x=>x.id)');assert len(ids)==len(set(ids))
                        if fault_case:
                            # Revalidate a real canonical session with the same
                            # timer as production, without refreshing loaded pages.
                            count_before=len([u for u in requests if '/rekap?' in u or '/rekap/selisih?' in u])
                            await page.evaluate('window.__savedReportCard=document.querySelector(".rekap-records article")')
                            async with page.expect_response(lambda r:'/rekap/konteks' in r.url and r.status==200):
                                await page.clock.fast_forward(16000)
                            await page.wait_for_function('window.__savedReportCard.isConnected')
                            assert len([u for u in requests if '/rekap?' in u or '/rekap/selisih?' in u])==count_before,'Session polling refreshed report data'
                            assert await page.evaluate('window.__savedReportCard===document.querySelector(".rekap-records article")'),'Session polling remounted cards'
                        first=page.locator('.rekap-records article').first
                        ident=await first.get_attribute('id')
                        await first.get_by_role('link',name='Lihat rincian',exact=True).click()
                        back=page.locator('a[aria-label="Kembali"]:visible').first
                        await back.wait_for(state='visible')
                        await back.click()
                        await page.locator('#'+ident).wait_for(state='visible',timeout=15000)
                        q=parse_qs(urlsplit(page.url).query);assert q['tab']==['rekap'] and q['batas']==['10' if width==1440 else '20']
                        await page.get_by_role('button',name='Filter periode',exact=False).click()
                        await page.get_by_label('Dari',exact=True).fill(f['today'])
                        await page.get_by_label('Sampai',exact=True).fill(f['today'])
                        await page.get_by_role('button',name='Terapkan periode',exact=True).click()
                        await page.wait_for_function("new URL(location.href).searchParams.get('halaman')==='1'")
                        await page.get_by_text('1.250,00 kg',exact=True).wait_for(state='visible')
                        await page.reload(wait_until='domcontentloaded');await page.get_by_text('1.250,00 kg',exact=True).wait_for(state='visible')
                        assert parse_qs(urlsplit(page.url).query)['dari']==[f['today']]
                        assert not errors,errors
                        assert not writes,writes
                        assert f'Company{83-f["company"]}' not in await page.locator('.rekap-records').inner_text()
                        if f['company']==41 and role==2 and width in (390,1440):
                            await page.screenshot(path=str(root/f'{kind}-{width}.png'),full_page=False)
                        cases.append({'width':width,'role':role,'read_only':True,'pagination_retry':True,'back':True,'filter_reload':True,'no_overflow':True,'requests':len(requests),'service_worker':'blocked for controlled HTTP503 injection' if fault_case else 'allowed','http503_injected':failed[0],'routine_session_snapshot_preserved':fault_case})
                        (root/f'browser-{f["company"]}-{kind}.json').write_text(json.dumps({'company':f['company'],'browser':kind,'cases':cases,'physical_phone':False,'physical_safari':False},indent=2))
                    except BaseException:
                        diagnostic={'company':f['company'],'kind':kind,'width':width,'role':role,'url':page.url,'routed_failure':failed[0],'article_count':await page.locator('.rekap-records article').count(),'overflow':await page.evaluate("[...document.querySelectorAll('main *')].filter(x=>x.getBoundingClientRect().right>innerWidth+1).slice(0,12).map(x=>({tag:x.tagName,cls:x.className,right:x.getBoundingClientRect().right}))"),'errors':errors,'writes':writes,'requests':requests[-30:],'body':(await page.locator('body').inner_text())[-6000:]}
                        (root/f'browser-failed-{f["company"]}-{kind}-{width}-{role}.json').write_text(json.dumps(diagnostic,indent=2))
                        await page.screenshot(path=str(root/f'browser-failed-{f["company"]}-{kind}-{width}-{role}.png'),full_page=False)
                        raise
                    finally:await ctx.close()
            ctx=await browser.new_context()
            try:
                await ctx.add_cookies([{'name':'timbangan_sesi','value':f['cookies']['1'],'url':f['base'],'httpOnly':True}]);page=await ctx.new_page();r=await page.goto(f['base']+'/timbangan/laporan');assert r.status==403
                assert await page.get_by_role('heading',name='Aktivitas periode terpilih').count()==0
            finally:await ctx.close()
        finally:await browser.close()
asyncio.run(main())
