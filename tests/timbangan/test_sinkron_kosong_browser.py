"""IndexedDB nyata; API fixture membuktikan urutan pemeriksaan sesi tetap."""
import json
from pathlib import Path
import pytest
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[2]

@pytest.mark.parametrize('browser_name',['chromium','webkit'])
@pytest.mark.parametrize('width',[390,1440])
@pytest.mark.parametrize('case',['kosong','terkirim','akun_lain','menunggu','sesi_lain','sesi_gagal'])
async def test_sinkron_kosong_tanpa_baca_sesi_dan_kiriman_tetap_dijaga(browser_name,width,case):
    events=[]
    html='''<!doctype html><meta charset="utf-8"><body data-akun-id="1"><main><form action="/timbangan/tiket/1" method="post" data-simpan-luring><input name="kunci" value="11111111-1111-4111-8111-111111111111"><input name="berat_kg" value="5000"><button type="submit">Simpan</button></form></main></body>'''
    async with async_playwright() as pw:
        browser=await getattr(pw,browser_name).launch()
        ctx=await browser.new_context(viewport={'width':width,'height':900},service_workers='block')
        page=await ctx.new_page()
        async def respond(route):
            req=route.request
            if req.url.endswith('/kiriman/sesi'):
                events.append('sesi')
                return await route.fulfill(status=401 if case=='sesi_gagal' else 200,json={'akun_id':'2' if case=='sesi_lain' else '1'})
            if req.method=='POST':
                events.append('POST');assert len(events)>=2 and events[-2]=='sesi'
                return await route.fulfill(status=422,json={'tersimpan':False,'pesan':'Isian fixture ditolak; salinan dipertahankan.'})
            return await route.fulfill(content_type='text/html',body=html)
        await ctx.route('**/*',respond)
        try:
            await page.goto('http://127.0.0.1:8765/timbangan/tiket/1')
            await page.add_script_tag(path=str(ROOT/'app/timbangan/static/luring.js'))
            await page.wait_for_function('window.timbanganLuring?.siap()')
            await page.evaluate('window.timbanganLuring.sinkronkan()')
            assert events==[]
            await page.locator('[name=berat_kg]').fill('5100')
            await page.wait_for_timeout(150)
            if case!='kosong':
                await page.evaluate('''async c=>{
                  const db=await new Promise((ok,no)=>{const r=indexedDB.open('timbangan-luring-v2');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
                  await new Promise((ok,no)=>{const t=db.transaction('kiriman','readwrite');let row={kunci:'22222222-2222-4222-8222-222222222222',akun:c==='akun_lain'?'2':'1',jalur:'/timbangan/tiket/1',status:'menunggu',created:1,label:'Fixture',waktu:new Date().toISOString(),data:[['kunci','22222222-2222-4222-8222-222222222222'],['berat_kg','5100']],lease:0};
                  // Native completed receipts already discard their payload.
                  if(c==='terkirim')row={kunci:row.kunci,akun:'1',status:'terkirim',tujuan:null,peringatan:null,pesan:null};
                  t.objectStore('kiriman').put(row);t.oncomplete=ok;t.onerror=()=>no(t.error)});db.close();
                }''',case)
            before=await page.evaluate('window.timbanganLuring.antrean()')
            for _ in range(3):await page.evaluate('window.timbanganLuring.sinkronkan()')
            after=await page.evaluate('window.timbanganLuring.antrean()')
            assert await page.locator('[name=berat_kg]').input_value()=='5100'
            assert '5100' in json.dumps(await page.evaluate('window.timbanganLuring.draf()'))
            if case in ('kosong','terkirim','akun_lain'):
                assert events==[] and before==after
            elif case=='menunggu':
                assert events.count('POST')==1 and events.count('sesi')>=1
                assert after[0]['status']=='periksa' and before[0]['data']==after[0]['data'] and before[0]['kunci']==after[0]['kunci']
            else:
                assert events.count('POST')==0 and events.count('sesi')>=1 and before==after
        finally:
            await ctx.close();await browser.close()
