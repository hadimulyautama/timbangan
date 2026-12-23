"""Four browser delta cases on existing synthetic app fixture; not physical-device QA."""
import os
from pathlib import Path
import pytest
from playwright.async_api import async_playwright
from sqlalchemy import select,func
from test_web import app_uji,klien,login,_jadi_super
from test_pengiriman_gabungan_browser import alamat_ui
from test_rincian_transfer_browser import browser_uji,buka
from app import database
from app.timbangan.models import TimbanganConfig,TimbanganAudit,TimbanganTransaksi
OUT=Path(os.getenv("UJI_OPERASIONAL_OUT","/tmp/teraflow-operasional-qa"))

@pytest.mark.parametrize("width",[390,1280])
@pytest.mark.parametrize("who,editable",[("budi",False),("wahid",True)])
async def test_operational_navigation_save_fallback(klien,app_uji,alamat_ui,monkeypatch,width,who,editable):
    monkeypatch.setenv("TERAFLOW_REACT_PENGATURAN","1");monkeypatch.setenv("TERAFLOW_REACT_OPERASIONAL","1");monkeypatch.setenv("TERAFLOW_SHELL_NAVIGATION","1")
    if editable:await _jadi_super(app_uji,who)
    await login(klien,who);OUT.mkdir(parents=True,exist_ok=True)
    async with async_playwright() as pw:
        browser,ctx,page=await browser_uji(pw,klien,alamat_ui,width)
        errors=[];posts=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:posts.append(r.url) if r.method=="POST" else None)
        try:
            await buka(page,alamat_ui+"/timbangan/pengaturan?bagian=sistem")
            await page.locator('a[href="/timbangan/pengaturan?bagian=operasional"]').click()
            await page.locator('[data-operational-key]').first.wait_for()
            assert await page.locator('[data-operational-key]').count()==7
            assert await page.locator('main [name=nilai]').count()==(7 if editable else 0)
            assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            await page.screenshot(path=str(OUT/f"operational-{width}-{who}.png"),full_page=True)
            if editable:
                first=page.locator('[data-operational-key=kapasitas_jembatan_kg]')
                await first.locator('[name=nilai]').fill('12.000')
                # Native writer receives one form despite two submits in the same task.
                await first.locator('form').first.evaluate('(f)=>{f.requestSubmit();f.requestSubmit()}')
                await page.wait_for_url(lambda u:'ok=' in str(u))
                assert len(posts)==1 and posts[0].endswith('/pengaturan')
                async with database.SessionLocal() as db:
                    row=await db.scalar(select(TimbanganConfig).where(TimbanganConfig.kunci=='kapasitas_jembatan_kg'))
                    assert row.nilai=='12000'
                    assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=='UBAH_SETELAN'))==1
                # Feedback remains Native; clean canonical URL returns to React.
                await buka(page,alamat_ui+'/timbangan/pengaturan?bagian=operasional')
                await page.get_by_role('button',name='Kembalikan bawaan',exact=True).click()
                await page.wait_for_url(lambda u:'ok=' in str(u))
                assert len(posts)==2
                async with database.SessionLocal() as db:
                    assert await db.scalar(select(func.count()).select_from(TimbanganConfig))==0
                    assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=='UBAH_SETELAN'))==2
                await buka(page,alamat_ui+'/timbangan/pengaturan?bagian=operasional')
                await page.locator('[data-operational-key]').first.wait_for()
            await page.locator('.set-kembali').click()
            await page.locator('[data-bagian=sistem] .set-pintu').wait_for()
            await page.go_back();await page.locator('[data-operational-key]').first.wait_for()
            await page.route('**/api/v1/pengaturan/operasional',lambda route:route.fulfill(status=503,json={'code':'READ_UNAVAILABLE'}))
            await page.reload()
            await page.get_by_role('link',name='Buka operasional lama',exact=True).click()
            await page.wait_for_url(lambda u:str(u)==alamat_ui+'/timbangan/pengaturan?bagian=operasional&mode=native',wait_until='domcontentloaded')
            assert 'mode=native' in page.url
            native_label=page.locator('main').get_by_text('Kapasitas jembatan timbang',exact=True)
            await native_label.wait_for(state='visible',timeout=5000)
            assert await native_label.count()==1
            assert await page.locator('main [name=nilai]').count()==(7 if editable else 0)
            assert not errors
            async with database.SessionLocal() as db:assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==0
        finally:await browser.close()


@pytest.mark.parametrize("width",[390,1280])
async def test_cancelled_navigation_recovers_native_submit(klien,app_uji,alamat_ui,monkeypatch,width):
    """Only the P2 delta: cancel before forwarding; recover and retry once."""
    import asyncio,json,time
    from playwright.async_api import expect
    monkeypatch.setenv("TERAFLOW_REACT_PENGATURAN","1")
    monkeypatch.setenv("TERAFLOW_REACT_OPERASIONAL","1")
    await _jadi_super(app_uji);await login(klien,"wahid")
    async with async_playwright() as pw:
        browser,ctx,page=await browser_uji(pw,klien,alamat_ui,width)
        release=asyncio.Event();held=[];errors=[]
        await page.add_init_script("window.__qaPageshow=0;addEventListener('pageshow',()=>window.__qaPageshow++)")
        page.on('pageerror',lambda e:errors.append(str(e)))
        async def delay_post(route):
            if route.request.method!='POST':return await route.continue_()
            held.append(route);await release.wait()
            try:await route.abort('aborted')
            except Exception:
                # Escape already cancelled this deliberately unforwarded request.
                if not page.is_closed() and route.request.failure is None:raise
        try:
            await buka(page,alamat_ui+'/timbangan/pengaturan?bagian=operasional')
            field=page.get_by_label('Kapasitas jembatan timbang',exact=True)
            await field.fill('18000')
            button=field.locator('xpath=ancestor::form').get_by_role('button',name='Simpan',exact=True)
            before=await page.evaluate('window.__qaPageshow')
            fail=[]
            page.on('requestfailed',lambda req: fail.append(req.failure) if req.method=='POST' else None)
            await button.evaluate('''el=>{
                window.__qaBtn=el;window.__qaLock=[];
                new MutationObserver(()=>window.__qaLock.push([el.disabled,performance.now()])).observe(el,{attributes:true,attributeFilter:['disabled']});
            }''')
            await page.route('**/timbangan/pengaturan',delay_post)
            async with page.expect_request(lambda r:r.method=='POST' and r.url==alamat_ui+'/timbangan/pengaturan'):
                await button.click(no_wait_after=True)
            try:
                await asyncio.wait_for(page.keyboard.press('Escape'),2)
            finally:
                release.set()
            await expect(button).to_be_disabled(timeout=3000)
            # No page replacement/pageshow or input reset is allowed to unlock it.
            await expect(button).to_be_enabled(timeout=10000)
            events=await button.evaluate('(el)=>window.__qaBtn===el && el.isConnected && window.__qaLock')
            assert [e[0] for e in events]==[True,False] and fail==['net::ERR_ABORTED']
            elapsed=events[1][1]-events[0][1]
            assert 7900<=elapsed<=10500
            assert await page.evaluate('window.__qaPageshow')==before
            assert await field.input_value()=='18000'
            assert len(held)==1
            async with database.SessionLocal() as db:
                assert await db.scalar(select(func.count()).select_from(TimbanganConfig))==0
                assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=='UBAH_SETELAN'))==0
            await page.unroute('**/timbangan/pengaturan',delay_post)
            await button.click()
            await page.wait_for_url(lambda u:'ok=' in str(u),wait_until='domcontentloaded')
            async with database.SessionLocal() as db:
                assert (await db.scalar(select(TimbanganConfig).where(TimbanganConfig.kunci=='kapasitas_jembatan_kg'))).nilai=='18000'
                assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=='UBAH_SETELAN'))==1
                assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==0
            assert not errors
            (OUT/f'delta-{width}.json').write_text(json.dumps(dict(width=width,held=len(held),failure=fail,ms=round(elapsed,2),same_element=True,no_pageshow=True,retained='18000',before_retry_config_and_audits=0,final_audits=1,weighings=0)))
        finally:
            release.set();await browser.close()
