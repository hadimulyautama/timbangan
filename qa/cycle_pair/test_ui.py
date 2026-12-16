"""Only the missing UI + image gate. No production input or old suite replay."""
import asyncio,json,os,re,subprocess,sys
from pathlib import Path
from uuid import uuid4
import pytest
from playwright.async_api import async_playwright,expect
from sqlalchemy import select,text
from app.models import User
from app.services import barang_keluar as bk
from tests.pg.test_barang_keluar import gudang,_stok
from support import paired,close,numbers,CONTROL,BASE
pytestmark=pytest.mark.asyncio
OUT=Path(os.environ['PAIR_OUT'])

async def cookies(context,jar,url):
 await context.add_cookies([dict(name=k,value=v,url=url)for k,v in jar.items()])

async def snap(page,name,width):
 assert await page.locator('body').is_visible()
 assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),name
 await page.screenshot(path=str(OUT/f'{width}-{name}.png'),full_page=True)

async def load_all(page,origin,rid):
 await page.goto(origin+f'/muatan?perintah={rid}')
 async with page.expect_response(lambda r:'/api/actions/muat-semua'in r.url and r.request.method=='POST')as saved:
  await page.get_by_role('button',name='Muat semua sesuai perintah',exact=True).click()
 response=await saved.value;assert response.status==200
 return(await response.json())['siklus']

@pytest.mark.parametrize('width',[390,1280])
async def test_ui_image_pair(pg,gudang,monkeypatch,width):
 monkeypatch.setenv('PADIFLOW_SIKLUS_OPERATOR_V2','1')
 state=await paired(pg,gudang,monkeypatch);rec,pf,h,m,native,profile,proc,server,*_=state
 pfurl=f'http://127.0.0.1:{server.config.port}';tfurl=str(native.base_url).rstrip('/')
 from app.config import settings
 monkeypatch.setattr(settings,'teraflow_web_url',tfurl)
 errors=[];contexts=[]
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch()
   async def context(jar,url):
    c=await browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce');contexts.append(c);await cookies(c,jar,url);p=await c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:asyncio.create_task(d.accept()));return c,p
   opctx,op=await context(pf.cookies,pfurl);actx,admin=await context(pf._cycle_admin_cookies,pfurl);tctx,tp=await context(native.cookies,tfurl)
   try:
    await op.goto(pfurl+f'/barang-keluar/{rec.rec.id}/siklus-timbang')
    await expect(op.locator('[data-siklus-bind]')).to_have_count(0)
    await op.get_by_role('button',name='Mulai siklus timbang',exact=True).click()
    await expect(op.locator('[data-siklus-tujuan]')).to_have_attribute('href',re.compile(r'siklus_pengiriman_id='))
    await expect(op.locator('[data-siklus-tujuan]')).to_be_visible()
    target=await op.locator('[data-siklus-tujuan]').get_attribute('href');cid=target.split('siklus_pengiriman_id=')[1]
    await tp.goto(target)
    await tp.locator('[name=nomor_polisi]').fill('B 1234 XY');await tp.locator('[name=nama_sopir]').fill('Sopir sintetik');await tp.locator('[name=berat_kg]').fill('3780')
    await tp.get_by_role('button',name='Simpan timbang pertama',exact=True).click();await tp.wait_for_url('**/timbangan/transaksi/*')
    tid=int(re.search(r'/transaksi/(\d+)',tp.url)[1]);await expect(tp.get_by_text('Binding PadiFlow tertunda.',exact=False)).to_be_visible();await snap(tp,'pending-binding',width)
    await admin.goto(pfurl+f'/barang-keluar/{rec.rec.id}')
    await admin.get_by_role('link',name='Pilih tiket armada',exact=True).click()
    await admin.locator('[data-siklus-bind]').click();await expect(admin.get_by_text('Tautan identitas terkonfirmasi',exact=False)).to_be_visible()
    await snap(admin,'admin-binding',width)
    first=await load_all(op,pfurl,rec.rec.id);assert first['siklus_id']==cid and first['versi_sumber']==1
    await tp.goto(tfurl+f'/timbangan/tiket/{tid}')
    await tp.locator('[name=berat_kg]').fill('13810');await tp.wait_for_function('Boolean(document.querySelector("[name=cycle_proof]").value)')
    await snap(tp,'second-preview',width)
    await tp.get_by_role('button',name='Selesaikan penimbangan',exact=True).click();await tp.wait_for_url('**/timbangan/transaksi/*')
    old=await numbers(pg,tid);assert old['berat_acuan_kg']==8000 and old['berat_barang_kg']==10014 and old['history_rows']==1
    async with pg()as db:await bk.tambah_baris(db,user=await db.get(User,gudang['adm']),rec_id=rec.rec.id,baris=bk.BarisPerintah(tipe='finished_goods',sku_id=gudang['sku'],std_id=gudang['std'],jumlah_karung=80))
    assert(await numbers(pg,tid))['berat_acuan_kg']==8000 and await _stok(pg,gudang)==2000
    fresh=await load_all(op,pfurl,rec.rec.id);assert fresh['siklus_id']==cid and fresh['versi_sumber']==2
    async with pg()as db:await db.execute(text('UPDATE kemasan_tara SET tara_per_karung_kg=0.99'));await db.commit()
    await tp.goto(tfurl+f'/timbangan/transaksi/{tid}/koreksi')
    await tp.locator('.kc-documents > summary').click();await tp.locator('[name=perbarui_muatan]').check();await tp.locator('[name=alasan]').first.fill('Acuan normatif8 ke10; bacaan fisik tetap')
    await tp.wait_for_function('Boolean(document.querySelector("[name=cycle_proof]").value)')
    proof_body=await tp.locator('form[data-cf-preview]').evaluate('(f)=>Object.fromEntries(new FormData(f))')
    (CONTROL/'lose-ack').write_text('once')
    await tp.get_by_role('button',name='Simpan koreksi',exact=True).click();await tp.wait_for_url('**/timbangan/transaksi/*?ok=*')
    await expect(tp.get_by_text('Hasil timbang lokal tersimpan. Verifikasi PadiFlow tertunda.',exact=True)).to_be_visible();await snap(tp,'ack-pending',width)
    changed=await numbers(pg,tid);assert changed['berat_acuan_kg']==10000 and changed['selisih_kg']==14 and changed['correction_audits']==1
    for k in('id','kode','kunci_kiriman','timbang1_kg','timbang2_kg','total_tara_kg','berat_barang_kg','history_rows'):assert changed[k]==old[k],k
    await tp.reload()
    await tp.get_by_role('button',name='Coba verifikasi lagi',exact=True).click();await tp.wait_for_url('**/timbangan/transaksi/*?ok=*')
    await expect(tp.get_by_text('PadiFlow mengonfirmasi acuan yang tersimpan.',exact=False)).to_be_visible();await snap(tp,'ack-confirmed',width)
    assert(await numbers(pg,tid))==changed and await _stok(pg,gudang)==0
    await tp.goto(tfurl+'/timbangan/transaksi?mode=native');await expect(tp.locator('main')).to_contain_text(changed['kode']);await snap(tp,'history-one-ticket',width)
    await tp.go_back();await expect(tp.locator('main')).to_contain_text(changed['kode']);assert(await numbers(pg,tid))['history_rows']==1
    assert not errors,errors
    if width==1280:
     # Existing same-ticket no-op creates only a durable pending retry for
     # the subsequent exact-image flag-off probe; no second correction audit.
     from support import tf_correction
     path,no_op=await tf_correction(native,tid)
     (CONTROL/'lose-ack').write_text('once')
     pending=await native.post(path,data=no_op);assert 'tertunda' in pending.text
     assert(await numbers(pg,tid))==changed
     async with pg()as db:
      account=(await db.execute(text('SELECT akun_id FROM timbangan_akun WHERE id=:id'),dict(id=profile))).scalar_one()
     from app.web import security as pf_security
     op_account=pf_security.baca_token(pf.cookies.get(pf_security.NAMA_COOKIE))[0]
     (OUT/'image-input.json').write_text(json.dumps(dict(tid=tid,cid=cid,rid=rec.rec.id,account=account,operator_account=op_account,key=no_op['cycle_key'])))
    (OUT/f'{width}-receipt.json').write_text(json.dumps(dict(width=width,outcome='PASS',synthetic=True,production=False,one_history_row=True,one_correction_audit=True,measurement_invariant=True,normative_reference=[8000,10000],image_heads=None,pins=json.loads(Path(__file__).with_name('pins.json').read_text())),indent=2)+'\n')
   except Exception:
    diagnostic={}
    for label,page in [('operator',op),('admin',admin),('native',tp)]:
     try:
      diagnostic[label]=dict(url=page.url,text=(await page.locator('body').inner_text())[-16000:])
      await page.screenshot(path=str(OUT/f'{width}-failure-{label}.png'),full_page=True)
     except Exception as exc:diagnostic[label]=dict(observation_error=type(exc).__name__)
    (OUT/f'{width}-failure.json').write_text(json.dumps(diagnostic,indent=2)+'\n')
    raise
   finally:
    for c in contexts:await c.close()
    await browser.close()
 finally:await close(state)
