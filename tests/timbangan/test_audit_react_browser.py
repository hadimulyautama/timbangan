"""Gate daftar audit melalui entry operator; memori sintetis, bukan produksi."""
import os
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import pytest
from playwright.async_api import async_playwright,expect
from sqlalchemy import select,func
from test_web import app_uji,klien
from test_audit_react import super_login,seed
from test_pengiriman_gabungan_browser import alamat_ui
from test_rincian_transfer_browser import browser_uji,buka
from app import database
from app.timbangan.db import sekarang
from app.timbangan.models import TimbanganAudit,TimbanganTransaksi,TimbanganCetak,TimbanganConfig
OUT=Path(os.getenv('UJI_AUDIT_OUT','/tmp/teraflow-audit-react'))
async def counts():
    async with database.SessionLocal() as db:
        return [await db.scalar(select(func.count()).select_from(model)) for model in (TimbanganAudit,TimbanganTransaksi,TimbanganCetak,TimbanganConfig)]
@pytest.mark.parametrize('width',[390,1280])
async def test_audit_operator_entry_filters_history_native_recovery(klien,app_uji,alamat_ui,monkeypatch,width):
    monkeypatch.setenv('TERAFLOW_REACT_AUDIT','1')
    await super_login(klien,app_uji);await seed()
    async with database.SessionLocal() as db:
        stamp=sekarang()
        for n in range(51):db.add(TimbanganAudit(waktu=stamp,aksi='KOREKSI',entitas='transaksi',entitas_id=str(n),ringkasan='PAGINASI SINTETIS '+str(n)))
        await db.commit()
    before=await counts();OUT.mkdir(parents=True,exist_ok=True)
    async with async_playwright() as pw:
        browser,ctx,page=await browser_uji(pw,klien,alamat_ui,width,browser=os.getenv('UJI_BROWSER','chromium'))
        errors=[];writes=[];api=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:writes.append(r.url) if r.method!='GET' else None)
        page.on('response',lambda r:api.append(r.url) if '/api/v1/audit?' in r.url else None)
        async def filter_by(text):
            await page.get_by_label('Cari',exact=True).fill(text)
            await page.get_by_role('button',name='Terapkan',exact=True).click()
        items=page.locator('[data-audit-id]')
        try:
            await buka(page,alamat_ui+'/timbangan/pengaturan?bagian=pengguna')
            await page.locator('a[href="/timbangan/audit"]').click()
            await expect(items).to_have_count(20)
            await expect(page.get_by_label('Jumlah data per halaman')).to_have_value('20')
            await page.evaluate("window.__auditHeader=document.querySelector('header.bar');window.__auditMarker='same-document'")
            await filter_by('SINTETIS angka')
            summary=page.locator('summary').filter(has_text='SINTETIS angka dipertahankan')
            await summary.wait_for();await summary.click();details=summary.locator('..')
            prior=details.locator('section[aria-label="Sebelum"]');after=details.locator('section[aria-label="Sesudah"]')
            assert await prior.get_by_text('13990.5',exact=True).is_visible()
            assert await after.get_by_text('13990.5',exact=True).is_visible()
            assert await prior.get_by_text('0.0858',exact=True).is_visible()
            assert await after.get_by_text('<img src=x onerror=alert(1)>',exact=True).is_visible()
            assert await page.locator('main img').count()==0
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            tail=details.locator('.bantu');await tail.evaluate("e=>e.scrollIntoView({block:'center',inline:'center',behavior:'instant'})")
            assert await tail.evaluate("e=>{const r=e.getBoundingClientRect(),n=document.querySelector('.tf-bottom'),b=n?.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))&&(!n||getComputedStyle(n).display==='none'||r.bottom<=b.top)}")
            await page.screenshot(path=str(OUT/f'audit-{width}.png'),full_page=True)
            await filter_by('SINTETIS akun dihapus')
            actor=items.filter(has_text='SINTETIS akun dihapus').locator('[data-audit-actor]')
            await expect(actor).to_have_text('Nama historis akun dihapus');await expect(actor.locator('span')).to_have_text('akun dihapus')
            await filter_by('SINTETIS perbaikan')
            actor=items.filter(has_text='SINTETIS perbaikan').locator('[data-audit-actor]')
            await expect(actor).to_have_text('perbaikan sistem sistem');await expect(actor.locator('span')).to_have_text('sistem')
            await filter_by('PAGINASI SINTETIS')
            for limit in (10,20,50,100):
                await page.get_by_label('Jumlah data per halaman').select_option(str(limit))
                await expect(items).to_have_count(min(limit,51))
                assert await page.evaluate("window.__auditMarker==='same-document'&&window.__auditHeader===document.querySelector('header.bar')")
                assert parse_qs(urlsplit(page.url).query)['per_halaman']==[str(limit)]
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            if width>=1200:
                await page.get_by_label('Jumlah data per halaman').select_option('50');await expect(items).to_have_count(50)
                first=await items.evaluate_all('es=>es.map(e=>e.dataset.auditId)')
                await page.get_by_role('link',name='Berikutnya',exact=True).click();await expect(items).to_have_count(1)
                second=await items.evaluate_all('es=>es.map(e=>e.dataset.auditId)');assert not set(first)&set(second)
                await page.go_back();await expect(items).to_have_count(50)
                await page.go_forward();await expect(items).to_have_count(1)
                await page.go_back();await expect(items).to_have_count(50)
                expected_native=50
            else:
                await page.get_by_label('Jumlah data per halaman').select_option('10');await expect(items).to_have_count(10)
                assert not any(parse_qs(urlsplit(u).query).get('hal')==['2'] for u in api)
                failed=False
                async def fail_once(route):
                    nonlocal failed
                    if parse_qs(urlsplit(route.request.url).query).get('hal')==['2'] and not failed:
                        failed=True;return await route.fulfill(status=503,json={'code':'READ_UNAVAILABLE'})
                    return await route.continue_()
                await page.route('**/api/v1/audit?*',fail_once)
                await page.mouse.wheel(0,50000)
                await page.get_by_role('button',name='Coba lagi',exact=True).wait_for();assert await items.count()==10
                await page.get_by_role('button',name='Coba lagi',exact=True).click();await expect(items).to_have_count(20)
                ids=await items.evaluate_all('es=>es.map(e=>e.dataset.auditId)');assert len(set(ids))==20
                await page.unroute('**/api/v1/audit?*',fail_once)
                assert parse_qs(urlsplit(page.url).query)['hal']==['2']
                await page.reload();await expect(items).to_have_count(10)
                assert await items.evaluate_all('es=>es.map(e=>e.dataset.auditId)')==ids[10:]
                expected_native=10
            await page.route('**/api/v1/audit?*',lambda r:r.fulfill(status=503,json={'code':'READ_UNAVAILABLE'}))
            await page.reload();link=page.get_by_role('link',name='Buka jejak audit lama',exact=True);await link.wait_for();await link.click()
            await page.locator('form.saring').wait_for();assert 'mode=native' in page.url
            assert await page.locator('tbody tr').count()==expected_native
            nojs=await browser.new_context(java_script_enabled=False,viewport={'width':width,'height':920},service_workers='block')
            try:
                await nojs.add_cookies(await ctx.cookies());other=await nojs.new_page()
                await other.route('**/*',lambda r:r.continue_() if r.request.url.startswith(alamat_ui+'/') else r.abort())
                await other.goto(alamat_ui+'/timbangan/audit?cari=PAGINASI+SINTETIS&per_halaman=20')
                await other.get_by_role('link',name='Buka jejak audit lama',exact=True).click()
                assert 'mode=native' in other.url and await other.locator('tbody tr').count()==20
                await expect(other.get_by_label('Jumlah data per halaman')).to_have_value('20')
            finally:await nojs.close()
            assert not errors and not writes
        finally:await browser.close()
    assert await counts()==before
