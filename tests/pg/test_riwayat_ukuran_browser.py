"""Alur operator desktop/ponsel, pembacaan bertahap pada fixture kecil."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
import re
from pathlib import Path
import socket
from urllib.parse import parse_qs

import pytest
from playwright.async_api import async_playwright, expect
from sqlalchemy import event
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
import uvicorn

from app.timbangan.main import app
from app.timbangan.security import NAMA_COOKIE, buat_token
from tests.pg.test_riwayat_ukuran import siapkan_103
from tests.pg.test_batas_laporan_pg import snapshot

pytestmark = pytest.mark.asyncio


@asynccontextmanager
async def server(mesin, state):
    def readonly(conn,cursor,sql,*args):
        assert sql.startswith('SELECT'), 'GET menjalankan SQL selain baca'
    engine = mesin.kw['bind'].sync_engine
    async def local(scope,receive,send):
        if scope['type']=='http':
            r=Request(scope)
            if r.url.hostname!='127.0.0.1':return await Response(status_code=403)(scope,receive,send)
            if r.method=='POST' and r.url.path=='/timbangan/monitoring/aktivitas':
                return await Response(status_code=202)(scope,receive,send)
            if r.method not in ('GET','HEAD'):
                state['writes'].append(r.url.path)
                return await Response(status_code=405)(scope,receive,send)
            if r.url.path=='/timbangan/aliran':return await Response(status_code=503)(scope,receive,send)
            if r.url.path=='/timbangan/keadaan' and 'marker' in state:
                return await JSONResponse({'n':str(state['marker'])})(scope,receive,send)
            if r.url.path=='/timbangan/transaksi':
                state['requests'].append(r.url.query)
                if state.get('hold_next') and r.query_params.get('hal')=='3':
                    state['hold_next']=False
                    state['held'].set()
                    await state['release'].wait()
                if state.get('fail_next') and r.query_params.get('hal')=='2':
                    state['fail_next']=False
                    return await Response(status_code=503)(scope,receive,send)
        return await app(scope,receive,send)
    sock=socket.socket();sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    sock.bind(('127.0.0.1',int(os.environ['FIXTURE_HTTP_PORT'])));sock.listen(64);sock.setblocking(False)
    worker=uvicorn.Server(uvicorn.Config(local,log_level='error',lifespan='off',timeout_graceful_shutdown=3))
    event.listen(engine,'before_cursor_execute',readonly)
    task=asyncio.create_task(worker.serve(sockets=[sock]))
    try:
        for _ in range(400):
            if worker.started:break
            assert not task.done();await asyncio.sleep(.01)
        assert worker.started
        yield f'http://127.0.0.1:{sock.getsockname()[1]}'
    finally:
        worker.should_exit=True;await asyncio.wait_for(task,12);sock.close()
        event.remove(engine,'before_cursor_execute',readonly)


@pytest.mark.parametrize('width',[320,390,1440])
async def test_ukuran_desktop_dan_scroll_ponsel(mesin,monkeypatch,width):
    data,today=await siapkan_103(mesin,monkeypatch)
    before=await snapshot(mesin)
    state=dict(requests=[],writes=[],fail_next=False)
    result=dict(status='FAIL',engine=os.environ['OWNER_BROWSER'],width=width,production=False)
    try:
        async with server(mesin,state) as origin:
            async with async_playwright() as p:
                browser=await getattr(p,os.environ['OWNER_BROWSER']).launch(proxy={'server':origin})
                ctx=await browser.new_context(viewport=dict(width=width,height=850),is_mobile=width<700,has_touch=width<700,service_workers='allow')
                await ctx.add_cookies([dict(name=NAMA_COOKIE,value=buat_token(data['akun'][2].id),url=origin)])
                page=await ctx.new_page();errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                try:
                    await page.goto(origin+'/timbangan/transaksi',wait_until='load')
                    await expect(page.locator('.rh-item')).to_have_count(20)
                    await expect(page.get_by_label('Jumlah data per halaman')).to_have_value('20')
                    await page.locator('#pembuka').wait_for(state='hidden')
                    assert len(state['requests'])==1  # Tidak prefetch halaman lain saat dibuka.
                    if width<700:
                        state['fail_next']=True
                        await page.locator('[data-rh-more]').scroll_into_view_if_needed()
                        await expect(page.locator('[data-rh-more-status]')).to_contain_text('belum dapat dibaca')
                        await expect(page.locator('.rh-item')).to_have_count(20)
                        await page.get_by_role('button',name='Coba lagi',exact=True).click()
                        await expect(page.locator('.rh-item')).to_have_count(40)
                        # Setiap respons hanya 20 baris; penambahan tidak mengubah URL awal.
                        assert parse_qs(state['requests'][-1])['hal']==['2']
                        assert parse_qs(state['requests'][-1])['per_halaman']==['20']
                        assert page.url==origin+'/timbangan/transaksi'
                        ids=await page.locator('.rh-item').evaluate_all('(xs)=>xs.map(x=>Number(x.dataset.riwayatId))')
                        assert ids==sorted(ids,reverse=True) and len(set(ids))==40
                        await page.locator('.rh-item').nth(25).get_by_role('link',name='Detail',exact=False).click()
                        await page.wait_for_url(re.compile(r'/timbangan/transaksi/\d+'))
                        await page.locator('#pembuka').wait_for(state='hidden')
                        assert '/transaksi/' in page.url
                        # Jalur Kembali server menunjuk halaman asal kartu yang benar.
                        back=page.locator('.bar a[aria-label="Kembali"]')
                        assert 'hal=2' in (await back.get_attribute('href'))
                        await page.go_back(wait_until='load')
                        assert page.url==origin+'/timbangan/transaksi'
                        await page.reload(wait_until='load')
                        await expect(page.locator('.rh-item')).to_have_count(20)
                    else:
                        await page.locator('.rh-pagination a[rel=next]').click()
                        await page.wait_for_url(re.compile(r'[?&]hal=2(?:&|$)'))
                        await expect(page.locator('.rh-item')).to_have_count(20)
                        assert 'hal=2' in page.url
                        await expect(page.locator('[data-rh-more]')).to_be_hidden()
                    await page.locator('#pembuka').wait_for(state='hidden')
                    await page.get_by_label('Jumlah data per halaman').select_option('50')
                    await expect(page.locator('.rh-item')).to_have_count(50)
                    assert 'per_halaman=50' in page.url and 'hal=' not in page.url
                    await page.locator('#pembuka').wait_for(state='hidden')
                    await page.get_by_label('Cari tiket').fill('PAG-')
                    await page.get_by_label('Cari tiket').press('Enter')
                    await expect(page.locator('.rh-item')).to_have_count(40)
                    await expect(page.get_by_label('Jumlah data per halaman')).to_have_value('50')
                    assert 'cari=PAG-' in page.url and 'per_halaman=50' in page.url
                    await page.reload(wait_until='load')
                    await expect(page.locator('.rh-item')).to_have_count(40)
                    await page.go_back(wait_until='load')
                    await expect(page.locator('.rh-item')).to_have_count(50)
                    await page.go_forward(wait_until='load')
                    await expect(page.locator('.rh-item')).to_have_count(40)
                    if width<700:
                        await expect(page.locator('[data-rh-load-more]')).to_be_hidden()
                        await expect(page.locator('[data-rh-size-unit]')).to_have_text('kartu per muat')
                    await page.locator('#pembuka').wait_for(state='hidden')
                    assert not await page.evaluate('document.documentElement.scrollWidth>innerWidth')
                    await page.evaluate('async()=>{await navigator.serviceWorker.ready;}')
                    await page.locator('.rh-pagination').scroll_into_view_if_needed()
                    await page.evaluate('''async()=>{
                      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                      if(document.activeViewTransition)await document.activeViewTransition.finished;
                    }''')
                    await page.wait_for_function("document.getAnimations().every(a=>a.playState!=='running')",timeout=5000)
                    await page.screenshot(path=str(Path(os.environ['PHASE_OUT'])/f'riwayat-{width}.png'))
                    assert not errors,errors
                    result.update(status='PASS',requests=state['requests'],errors=errors,rows_per_response_bounded=True)
                finally:await ctx.close();await browser.close()
        assert not state['writes'] and await snapshot(mesin)==before
    finally:
        (Path(os.environ['PHASE_OUT'])/f'browser-{width}.json').write_text(json.dumps(result,indent=2)+'\n')


async def test_scroll_menunggu_pilihan_aksi_dan_tidak_memilih_baris_baru(mesin,monkeypatch):
    data,_=await siapkan_103(mesin,monkeypatch)
    before=await snapshot(mesin)
    state=dict(requests=[],writes=[])
    async with server(mesin,state) as origin:
        async with async_playwright() as p:
            browser=await getattr(p,os.environ['OWNER_BROWSER']).launch(proxy={'server':origin})
            ctx=await browser.new_context(viewport=dict(width=390,height=850),is_mobile=True,has_touch=True)
            await ctx.add_cookies([dict(name=NAMA_COOKIE,value=buat_token(data['akun'][1].id),url=origin)])
            page=await ctx.new_page()
            try:
                await page.goto(origin+'/timbangan/transaksi',wait_until='load')
                await page.locator('#pembuka').wait_for(state='hidden')
                await page.locator('[data-baris-pilih]').first.check()
                await page.locator('[data-rh-more]').scroll_into_view_if_needed()
                await expect(page.locator('[data-rh-more-status]')).to_contain_text('Selesaikan pilihan')
                await expect(page.locator('[data-rh-load-more]')).to_be_disabled()
                assert len(state['requests'])==1
                await page.locator('[data-baris-pilih]').first.uncheck()
                await page.locator('[data-rh-more]').scroll_into_view_if_needed()
                await expect(page.locator('.rh-item')).to_have_count(40)
                assert await page.locator('[data-baris-pilih]:checked').count()==0
                await expect(page.locator('[data-jumlah-dipilih]')).to_have_text('0')
                await page.locator('[data-baris-pilih]').nth(25).check()
                await expect(page.locator('[data-jumlah-dipilih]')).to_have_text('1')
                await expect(page.locator('[data-tombol-hapus-massal]')).to_be_enabled()
                await page.reload(wait_until='load')
                await expect(page.locator('.rh-item')).to_have_count(20)
                assert await page.locator('[data-baris-pilih]:checked').count()==0
            finally:await ctx.close();await browser.close()
    assert not state['writes'] and await snapshot(mesin)==before


@pytest.mark.parametrize('width',[320,390])
async def test_scroll_disesuaikan_setelah_refresh_native_dan_kembali(mesin,monkeypatch,width):
    data,_=await siapkan_103(mesin,monkeypatch)
    before=await snapshot(mesin)
    state=dict(requests=[],writes=[],marker=1,held=asyncio.Event(),release=asyncio.Event())
    async with server(mesin,state) as origin:
        async with async_playwright() as p:
            browser=await getattr(p,os.environ['OWNER_BROWSER']).launch(proxy={'server':origin})
            ctx=await browser.new_context(viewport=dict(width=width,height=850),is_mobile=True,has_touch=True)
            await ctx.add_cookies([dict(name=NAMA_COOKIE,value=buat_token(data['akun'][2].id),url=origin)])
            page=await ctx.new_page();errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            try:
                await page.goto(origin+'/timbangan/transaksi',wait_until='load')
                await page.locator('#pembuka').wait_for(state='hidden')
                await page.locator('[data-rh-more]').scroll_into_view_if_needed()
                await expect(page.locator('.rh-item')).to_have_count(40)
                # Refresh benar-benar melewati marker dan pemasangan native app.js.
                await page.locator('.rh-item').first.scroll_into_view_if_needed()
                await page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                await expect(page.locator('.rh-item')).to_have_count(20)
                await page.locator('[data-rh-more]').scroll_into_view_if_needed()
                await expect(page.locator('.rh-item')).to_have_count(40)
                assert parse_qs(state['requests'][-1])['hal']==['2']
                # Respons halaman lama yang tertahan tidak boleh masuk sesudah refresh.
                state['hold_next']=True
                await page.locator('[data-rh-more]').scroll_into_view_if_needed()
                await page.get_by_role('button',name='Muat lagi',exact=True).click()
                await asyncio.wait_for(state['held'].wait(),5)
                await page.locator('.rh-item').first.scroll_into_view_if_needed()
                state['marker']=2
                await page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                await expect(page.locator('.rh-item')).to_have_count(20)
                state['release'].set()
                await page.locator('[data-rh-more]').scroll_into_view_if_needed()
                await expect(page.locator('.rh-item')).to_have_count(40)
                assert parse_qs(state['requests'][-1])['hal']==['2']
                ids=await page.locator('.rh-item').evaluate_all('(xs)=>xs.map(x=>Number(x.dataset.riwayatId))')
                assert len(set(ids))==40 and ids==sorted(ids,reverse=True)
                # Kembali native dari detail kartu page 2 harus bisa menuju page 1.
                await page.locator('.rh-item').nth(25).get_by_role('link',name='Detail',exact=False).click()
                await page.wait_for_url(re.compile(r'/timbangan/transaksi/\d+'))
                await page.locator('#pembuka').wait_for(state='hidden')
                await page.locator('.bar a[aria-label="Kembali"]').click()
                await page.wait_for_url(re.compile(r'[?&]hal=2(?:&|$)'))
                await page.locator('#pembuka').wait_for(state='hidden')
                prev=page.locator('.rh-pagination [rel=prev]')
                await expect(prev).to_be_visible()
                await prev.click()
                await page.wait_for_url(lambda url: parse_qs(url.split('?',1)[-1]).get('hal')==['1'])
                await expect(page.locator('.rh-item')).to_have_count(20)
                assert not errors,errors
            finally:
                state['release'].set()
                await ctx.close();await browser.close()
    assert not state['writes'] and await snapshot(mesin)==before
