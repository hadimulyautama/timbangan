"""Operator detail/cetak entry points, synthetic SQLite and local Chromium only."""
from pathlib import Path
from copy import deepcopy
import os,json
import pytest
from playwright.async_api import async_playwright,expect
from profil_browser import mesin
from sqlalchemy import select,func
from test_web import app_uji,klien,login
from test_timbang_pertama_desain_browser import lokal,halaman
from test_koreksi_antarmuka import tiket
from test_rincian_retur import tautkan
from app import database
from app.timbangan import klien_produksi,rincian_masuk
from app.timbangan.models import TimbanganTransaksi,TimbanganAudit,TimbanganCetak

@pytest.mark.parametrize('width',[390,1280])
@pytest.mark.parametrize('legacy_qc',[False,True])
@pytest.mark.parametrize('native',[False,True])
async def test_detail_penerimaan_tanpa_qc(lokal,monkeypatch,width,legacy_qc,native,tmp_path):
    url,client=lokal
    tid=await tiket(selesai=native)
    await tautkan('wahid');await login(client,'wahid')
    async with database.SessionLocal() as db:
        t=await db.get(TimbanganTransaksi,tid)
        data=dict(tiket_id=tid,kode_tiket=t.kode,jenis_kode=t.jenis_kode,jasa=False,status='tercatat' if native else 'belum',cakupan='Gudang 1',berat_diterima_kg='9980.84' if native else None,keterangan_berat='Bobot tercatat',pesanan=None,catatan=[])
        if native:data['catatan']=[dict(id=1,model='gabah',kode='TERIMA-SINTETIS',pemilik='Pabrik',jasa_id=None,jasa_kode=None,berat_kg='9980.84',status='diproses',sementara=False,waktu='2026-12-20T03:00:00+00:00',petugas='Petugas penerimaan',lokasi=['Gudang 1'])]
        if legacy_qc:
            data['qc']={'status':'QC-RAHASIA','putaran':[{'waktu':'invalid-but-ignored','hasil':[['Nilai QC','QC-NILAI']]}]}
            for c in data['catatan']:c['qc']=data['qc']
        raw_before=(t.timbang1_kg,t.timbang2_kg,t.berat_barang_kg,t.total_tara_kg)
        before=[await db.scalar(select(func.count()).select_from(m)) for m in (TimbanganAudit,TimbanganCetak,TimbanganTransaksi)]
    async def read(*a,**kw):return deepcopy(data)
    monkeypatch.setattr(klien_produksi,'detail_masuk',read)
    # New frontend through the unchanged first-weigh detail URL.
    monkeypatch.setenv('TERAFLOW_REACT_BARANG_MASUK_UI','1')
    executable=os.environ.get('UJI_QC_CHROME')
    if executable:assert Path(executable).is_file()
    out=Path(os.environ.get('UJI_QC_OUT',str(tmp_path)));out.mkdir(parents=True,exist_ok=True)
    async with async_playwright()as pw:
        options = {'executable_path':executable,'args':['--no-sandbox','--disable-dev-shm-usage']} if executable else {}
        browser=await mesin(pw).launch(**options)
        ctx,page=await halaman(browser,url,client,width)
        errors=[];writes=[];api=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda q:writes.append(q.url)if q.method!='GET'else None)
        page.on('response',lambda q:api.append(q)if'/api/'in q.url else None)
        suffix='?mode=native'if native else'?ok=Timbang+pertama+tersimpan.'
        await page.goto(f'{url}/timbangan/transaksi/{tid}'+suffix)
        if native:
            await expect(page.locator('[data-detail-masuk]')).to_be_visible()
            await page.locator('#rd-penerimaan>summary').click()
            await expect(page.locator('#rd-penerimaan')).to_contain_text('TERIMA-SINTETIS')
            await expect(page.locator('#rd-penerimaan')).to_contain_text('Gudang 1')
            await expect(page.locator('#rd-penerimaan')).to_contain_text('diproses')
            await expect(page.locator('#rd-penerimaan')).to_contain_text('9.980,84 kg')
            # Print view uses canonical physical ticket data, no receipt QC fetch.
            printed=await client.get(f'/timbangan/transaksi/{tid}/cetak')
            assert printed.status_code==200 and 'QC-RAHASIA'not in printed.text and 'QC-NILAI'not in printed.text
        else:
            await expect(page.get_by_role('heading',name='Penerimaan PadiFlow')).to_be_visible()
            await expect(page.get_by_text('Belum ada catatan penerimaan',exact=True)).to_be_visible()
            assert page.url.endswith(suffix)
            responses=[await q.json()for q in api if q.status==200 and 'json'in q.headers.get('content-type','')]
            assert any(q.get('incoming')for q in responses)
            assert all('QC-RAHASIA'not in json.dumps(q)and 'QC-NILAI'not in json.dumps(q)for q in responses)
        html=await page.content()
        assert not any(x in html for x in ['QC-RAHASIA','QC-NILAI','Penerimaan &amp; QC','Mutu penerimaan','Status mutu penerimaan'])
        assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        await page.screenshot(path=str(out/f'{"native"if native else"react"}-{width}-qc{int(legacy_qc)}.png'),full_page=True)
        assert not errors and not writes,(errors,writes)
        await ctx.close();await browser.close()
    async with database.SessionLocal()as db:
        after=[await db.scalar(select(func.count()).select_from(m)) for m in (TimbanganAudit,TimbanganCetak,TimbanganTransaksi)]
        t=await db.get(TimbanganTransaksi,tid)
        assert before==after and raw_before==(t.timbang1_kg,t.timbang2_kg,t.berat_barang_kg,t.total_tara_kg)
    (out/f'case-{native}-{width}-{legacy_qc}.json').write_text(json.dumps(dict(outcome='PASS',native=native,width=width,legacy_qc=legacy_qc,raw_and_audit_unchanged=True,production=False,physical_phone=False,db='isolated in-memory SQLite, disposed by fixture'),indent=2))
