"""Official Chromium delta only; synthetic DB and isolated browser profiles."""
import asyncio,json,os,socket
from pathlib import Path
import pytest,uvicorn
from fastapi import FastAPI
from playwright.async_api import async_playwright,expect
from app.timbangan.web import pasang
from test_cycle_writer_v2 import ctx,first,fields,snapshot
pytestmark=pytest.mark.asyncio
OUT=Path(os.environ['ENTRY_OUT'])

async def put(page,store,row):
 await page.evaluate("""async([store,row])=>{await new Promise((ok,bad)=>{let r=indexedDB.open('timbangan-luring-v2',1);r.onsuccess=()=>{let db=r.result,t=db.transaction(store,'readwrite');t.objectStore(store).put(row);t.oncomplete=()=>{db.close();ok()};t.onerror=()=>bad(t.error)}})}""",[store,row])

@pytest.mark.parametrize('width',[390,1280])
async def test_shipping_entry_and_draft_recovery(ctx,width):
 c=ctx;cid,tid,_=await first(c);before=await snapshot(c,tid);app=FastAPI();pasang(app)
 with socket.socket()as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error',timeout_graceful_shutdown=2));task=asyncio.create_task(server.serve());origin=f'http://127.0.0.1:{port}'
 while not server.started:await asyncio.sleep(.05)
 errors=[]
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch()
   async def profile():
    ct=await browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce')
    await ct.add_cookies([dict(name=k,value=v,url=origin)for k,v in c.client.cookies.items()])
    page=await ct.new_page();page.on('pageerror',lambda e:errors.append(str(e)));return ct,page
   ct,page=await profile()
   try:
    # Real existing form and IndexedDB; no key repair, deletion or requeue.
    await page.goto(origin+f'/timbangan/tiket/{tid}?mode=native')
    await page.wait_for_function('window.timbanganLuring?.siap()')
    pairs=await page.locator('form[data-simpan-luring]').evaluate('(f)=>Array.from(new FormData(f).entries()).map(([k,v])=>[k,String(v)])')
    oldkey='legacy-invalid-draft-key'
    oldpairs=[[k,oldkey if k=='kunci'else'13810'if k=='berat_kg'else v]for k,v in pairs]
    draft=dict(id='1:legacy-fixture:second',akun='1',kunci=oldkey,jalur=f'/timbangan/tiket/{tid}',label='Timbang 2 sintetis lama',data=oldpairs,updated=1)
    pending=dict(kunci='11111111-1111-4111-8111-111111111111',akun='1',jalur=f'/timbangan/tiket/{tid}',label='Kiriman sintetis perlu diperiksa',data=pairs,status='periksa',created=1,pesan='Hasil pengiriman sebelumnya belum dipastikan')
    await put(page,'draf',draft);await put(page,'kiriman',pending)
    await page.goto(origin+'/timbangan/?mode=native')
    await page.locator('a[href="/timbangan/timbang/PENGIRIMAN"]').click()
    await expect(page.get_by_role('heading',name='Mulai dari pengiriman PadiFlow',exact=True)).to_be_visible()
    await expect(page.get_by_role('link',name='Buka Pengiriman di PadiFlow')).to_have_attribute('href',__import__('re').compile(r'/barang-keluar$'))
    assert 'Identitas/kunci siklus tidak sah.'not in await page.locator('main').inner_text()
    assert await page.locator('form[data-simpan-luring]').count()==0
    await page.wait_for_function('window.timbanganLuring?.siap()')
    saved=await page.evaluate('window.timbanganLuring.antrean()');assert len(saved)==1 and saved[0]==pending
    await page.screenshot(path=str(OUT/f'{width}-entry-with-drafts.png'),full_page=True)
    await page.locator('a.luring-draf__buka').filter(has_text='Timbang 2 sintetis lama').click()
    await page.wait_for_function('window.timbanganLuring?.siap()')
    assert await page.locator('[name=kunci]').input_value()==oldkey
    assert await page.locator('[name=berat_kg]').input_value()=='13810'
    assert (await page.evaluate('window.timbanganLuring.antrean()'))==[pending]
    assert await snapshot(c,tid)==before
    await page.screenshot(path=str(OUT/f'{width}-legacy-draft-preserved.png'),full_page=True)
   finally:await ct.close()
   # Separate control profile: a known-unsent valid draft, no uncertain queue.
   ct,page=await profile()
   try:
    await page.goto(origin+f'/timbangan/tiket/{tid}?mode=native')
    await page.wait_for_function('window.timbanganLuring?.siap()')
    pairs=await page.locator('form[data-simpan-luring]').evaluate('(f)=>Array.from(new FormData(f).entries()).map(([k,v])=>[k,String(v)])')
    key=dict(pairs)['kunci'];pairs=[[k,'13810'if k=='berat_kg'else v]for k,v in pairs]
    draft=dict(id='1:valid-fixture:second',akun='1',kunci=key,jalur=f'/timbangan/tiket/{tid}',label='Timbang 2 sintetis sah',data=pairs,updated=2)
    await put(page,'draf',draft)
    await page.goto(origin+'/timbangan/timbang/PENGIRIMAN')
    await page.wait_for_function('window.timbanganLuring?.siap()')
    await page.locator('a.luring-draf__buka').filter(has_text='Timbang 2 sintetis sah').click()
    await page.wait_for_function('window.timbanganLuring?.siap()')
    await expect(page.locator('[name=berat_kg]')).to_have_value('13810')
    try:
     await page.wait_for_function('Boolean(document.querySelector("[name=cycle_proof]").value)',timeout=15000)
    except Exception:
     await page.screenshot(path=str(OUT/f'{width}-failure-valid-draft.png'),full_page=True)
     (OUT/f'{width}-failure-valid-draft.json').write_text(json.dumps(dict(url=page.url,text=await page.locator('main').inner_text(),errors=errors)))
     raise
    assert await page.locator('[name=kunci]').input_value()==key
    assert await page.locator('[name=berat_kg]').input_value()=='13810'
    c.state['timeout']=True
    await page.get_by_role('button',name='Selesaikan penimbangan',exact=True).click()
    await page.wait_for_url(f'**/timbangan/transaksi/{tid}*')
    await expect(page.get_by_text('Hasil timbang lokal tersimpan. Verifikasi PadiFlow tertunda.',exact=True)).to_be_visible()
    after=await snapshot(c,tid);assert after['tickets']==1 and after['first']==3780 and after['second']==13810 and after['tare']==16 and after['goods']==10014
    c.state['timeout']=False
    await page.get_by_role('button',name='Coba verifikasi lagi',exact=True).click()
    await expect(page.get_by_text('PadiFlow mengonfirmasi acuan yang tersimpan.',exact=False)).to_be_visible()
    assert await snapshot(c,tid)==after
    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    await page.screenshot(path=str(OUT/f'{width}-valid-draft-same-ticket.png'),full_page=True)
    assert not errors,errors
    (OUT/f'{width}-receipt.json').write_text(json.dumps(dict(outcome='PASS',width=width,entry='home-link',legacy_draft_key_retained=True,uncertain_queue_unchanged=True,valid_draft_key_retained=True,one_ticket=True,physical_tare_invariant=True,production=False))+'\n')
   finally:await ct.close()
   await browser.close()
 finally:server.should_exit=True;await task
