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
