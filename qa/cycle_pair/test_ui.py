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

async def image_gate(pg,state,tid,cid,rec,body,width):
 """Actual Dockerfile image entrypoint + app routes; no altered product files.
 Docker runs on the disposable official runner only, with synthetic env.
 ASGI probe avoids launching unrelated background/provider workers.
 """
 rec0,pf,h,m,native,profile,proc,server,task,log=state
 before=await numbers(pg,tid)
 async with pg()as db:
  account=(await db.execute(text('SELECT akun_id FROM timbangan_akun WHERE id=:id'),dict(id=profile))).scalar_one()
 # Native image retries an already-committed intent after flags are off.
 from app.web import security as pf_security
 operator_account=pf_security.baca_token(pf.cookies.get(pf_security.NAMA_COOKIE))[0]
 args=dict(tid=tid,cid=cid,rid=rec.rec.id,account=account,operator_account=operator_account,key=body['cycle_key'])
 probe=Path(__file__).with_name('image_probe.py')
 env={k:v for k,v in os.environ.items()if k in('DATABASE_URL','UJI_PG_URL','HMU_COMPANY_ID','HMU_RUANG_DATA','SECRET_KEY','APP_TIMEZONE')}
 env.update(PADIFLOW_SIKLUS_OPERATOR_V2='0',TERAFLOW_SIKLUS_PENGIRIMAN_V2='0',TIMBANGAN_SECRET_KEY='synthetic-pair-native-only',PRODUKSI_API_URL=f'http://127.0.0.1:{server.config.port}',PRODUKSI_API_TOKEN='synthetic-cycle-authority',PERAN_PROSES='web',PAIR_IMAGE_ARGS=json.dumps(args))
 for app,image in [('padiflow','cycle-pf:exact'),('teraflow','cycle-tf:exact')]:
  command=['docker','run','--rm','--network','host','--name',f'cycle-owned-{width}-{app}']
  for k,v in env.items():command+=['--env',k+'='+v]
  command+=['--env','PAIR_IMAGE_APP='+app,'--volume',str(probe)+':/probe.py:ro',image,'python','/probe.py']
  child=await asyncio.create_subprocess_exec(*command,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
  out,err=await child.communicate();assert child.returncode==0,(out+err).decode()[-4000:]
  assert 'IMAGE_PROBE_PASS' in out.decode()
  (OUT/f'{width}-{app}-image.log').write_bytes(out+err)
 assert(await numbers(pg,tid))==before
 async with pg()as db:
  heads=[(await db.execute(text('SELECT version_num FROM '+t))).scalar_one()for t in('alembic_version','alembic_version_timbangan')]
 assert heads==['0136_siklus_timbang','0052_siklus_pengiriman']
 return heads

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
    # Rollback image probe only once: Native retry must work with flags off.
    if width==1280:
     monkeypatch.setenv('PADIFLOW_SIKLUS_OPERATOR_V2','0');(CONTROL/'flags-off').write_text('1')
     heads=await image_gate(pg,state,tid,cid,rec,proof_body,width)
     monkeypatch.setenv('PADIFLOW_SIKLUS_OPERATOR_V2','1');(CONTROL/'flags-off').unlink()
    else:heads=None
    await tp.reload()
    if width==390:await tp.get_by_role('button',name='Coba verifikasi lagi',exact=True).click();await tp.wait_for_url('**/timbangan/transaksi/*?ok=*')
    await expect(tp.get_by_text('PadiFlow mengonfirmasi acuan yang tersimpan.',exact=False)).to_be_visible();await snap(tp,'ack-confirmed',width)
    assert(await numbers(pg,tid))==changed and await _stok(pg,gudang)==0
    await tp.goto(tfurl+'/timbangan/transaksi?mode=native');await expect(tp.locator('main')).to_contain_text(changed['kode']);await snap(tp,'history-one-ticket',width)
    await tp.go_back();await expect(tp.locator('main')).to_contain_text(changed['kode']);assert(await numbers(pg,tid))['history_rows']==1
    assert not errors,errors
    (OUT/f'{width}-receipt.json').write_text(json.dumps(dict(width=width,outcome='PASS',synthetic=True,production=False,one_history_row=True,one_correction_audit=True,measurement_invariant=True,normative_reference=[8000,10000],image_heads=heads,pins=json.loads(Path(__file__).with_name('pins.json').read_text())),indent=2)+'\n')
   finally:
    for c in contexts:await c.close()
    await browser.close()
 finally:await close(state)
