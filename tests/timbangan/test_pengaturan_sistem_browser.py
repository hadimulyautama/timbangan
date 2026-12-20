"""Prepared browser delta for the official runner; synthetic app fixture only."""
import os
from pathlib import Path
import pytest
from playwright.async_api import async_playwright
from sqlalchemy import select, func
from test_web import app_uji, klien, login
from test_pengiriman_gabungan_browser import alamat_ui
from test_rincian_transfer_browser import browser_uji, buka
from app import database
from app.timbangan.models import TimbanganTransaksi, TimbanganAudit, TimbanganCetak, TimbanganConfig

OUT = Path(os.environ.get("UJI_SISTEM_OUT", "/tmp/uji-sistem-teraflow"))

async def counts():
    async with database.SessionLocal() as db:
        return [await db.scalar(select(func.count()).select_from(model))
                for model in (TimbanganTransaksi,TimbanganAudit,TimbanganCetak,TimbanganConfig)]

@pytest.mark.parametrize("width",[390,1280])
@pytest.mark.parametrize("who,admin",[("budi",False),("wahid",True)])
async def test_system_catalog_navigation_and_native_recovery(klien,alamat_ui,monkeypatch,width,who,admin):
    monkeypatch.setenv("TERAFLOW_REACT_PENGATURAN","1")
    monkeypatch.setenv("TERAFLOW_SHELL_NAVIGATION","1")
    await login(klien,who)
    before=await counts();OUT.mkdir(parents=True,exist_ok=True)
    async with async_playwright() as pw:
        browser,ctx,page=await browser_uji(pw,klien,alamat_ui,width,browser=os.environ.get("UJI_BROWSER","chromium"))
        errors=[];writes=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.on("request",lambda request:writes.append(request.url) if request.method!="GET" else None)
        try:
            await buka(page,alamat_ui+"/timbangan/pengaturan")
            await page.locator('.set-kategori').wait_for()
            await page.evaluate("window.__systemNav=document.querySelector('#menu-timbang');window.__systemLabel=window.__systemNav.querySelector('.bawah__teks')")
            await page.locator('.set-kategori__baris[href$="bagian=sistem"]').click()
            await page.locator('[data-pengaturan][data-bagian=sistem]').wait_for()
            await page.locator('[data-uji=baris-versi]').wait_for()
            assert await page.evaluate("window.__systemNav===document.querySelector('#menu-timbang') && window.__systemLabel===document.querySelector('#menu-timbang .bawah__teks')")
            assert await page.locator('main').get_by_text("Sesi & keamanan",exact=True).count()==int(admin)
            assert await page.locator('main form,main input').count()==0
            assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert await page.locator('a[href="/timbangan/pengaturan?bagian=operasional"]').count()==1
            await page.screenshot(path=str(OUT/f"system-{width}-{who}.png"),full_page=True)
            await page.locator('.set-kembali').click();await page.locator('.set-kategori').wait_for()
            assert await page.evaluate("window.__systemNav===document.querySelector('#menu-timbang') && window.__systemLabel===document.querySelector('#menu-timbang .bawah__teks')")
            # A response outage offers the explicit existing Native fallback.
            await page.route("**/api/v1/pengaturan/sistem",lambda route:route.fulfill(status=503,json={"code":"READ_UNAVAILABLE"}))
            await page.locator('.set-kategori__baris[href$="bagian=sistem"]').click()
            fallback=page.get_by_role("link",name="Buka sistem lama",exact=True)
            await fallback.wait_for();await fallback.click()
            await page.locator('[data-pengaturan][data-bagian=sistem]').wait_for()
            assert "mode=native" in page.url
            assert await page.locator('main').get_by_text("Identitas pada bukti timbang",exact=True).count()==1
            assert not errors and not writes
            # No-JS starts at the same canonical route and uses its noscript link.
            nojs=await browser.new_context(java_script_enabled=False,viewport={"width":width,"height":920},service_workers="block")
            await nojs.add_cookies(await ctx.cookies())
            other=await nojs.new_page()
            await other.route("**/*",lambda route:route.continue_() if route.request.url.startswith(alamat_ui+"/") else route.abort())
            await other.goto(alamat_ui+"/timbangan/pengaturan?bagian=sistem")
            await other.get_by_role("link",name="Buka sistem lama",exact=True).click()
            await other.locator('[data-pengaturan][data-bagian=sistem]').wait_for()
            assert "mode=native" in other.url
            await nojs.close()
        finally:
            await browser.close()
    assert await counts()==before
