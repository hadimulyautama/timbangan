"""Migrasi baca hasil selesai; form dan keputusan pemeriksaan tetap Native."""
import json
from pathlib import Path
import pytest
from sqlalchemy import select
from test_web import app_uji,klien,login
from test_detail_truk_react import seed
from test_detail_react import fingerprint
from app import database
from app.timbangan import service
from app.timbangan.models import TimbanganPemeriksaan,TimbanganTransaksi,TimbanganAkun
from app.timbangan.db import sekarang
from app.timbangan.detail.persistence import dao
pytestmark=pytest.mark.asyncio
API='/timbangan/api/v3/detail'
async def exam(status='SELESAI',ident=2):
    async with database.SessionLocal() as db:
        p=TimbanganPemeriksaan(transaksi_id=ident,status=status,kategori_hasil='SELISIH_WAJAR' if status=='SELESAI' else None,catatan_resolusi='Temuan <script>contoh</script>\nBaris kedua' if status=='SELESAI' else None,ditutup_pada=sekarang() if status=='SELESAI' else None,dilaporkan_ke='Penanggung jawab sintetis',langkah_ulang_timbang='PRIVATE-STEP-ONLY');db.add(p);await db.commit();return p.id
async def test_completed_contract_matches_native_visible_fields_and_old_clients_stay_native(klien):
    await seed();ident=await exam()
    from jsonschema import Draft202012Validator
    spec=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/detail-v3.json').read_text());validator=Draft202012Validator({'$ref':'#/components/schemas/Detail','components':spec['components']})
    for actor in ('budi','wahid'):
        await login(klien,actor);before=await fingerprint()
        for version in (1,2):assert (await klien.get(f'/timbangan/api/v{version}/detail?id=2')).json()['state']=='native'
        r=await klien.get(API,params={'id':2,'kembali':'/timbangan/transaksi?hal=2&per_halaman=50'});assert r.status_code==200;validator.validate(r.json());j=r.json();p=j['ticket']['pemeriksaan']
        assert j['contract']==3 and p['id']==ident and p['status']=='SELESAI' and p['kategori_label']=='Selisih masih wajar'
        assert 'PRIVATE-STEP-ONLY' not in r.text and 'langkah_ulang_timbang' not in r.text and 'ditutup_oleh_id' not in r.text
        assert p['catatan_resolusi']=='Temuan <script>contoh</script>\nBaris kedua' and j['ticket']['berat_barang_kg']=='9999.865'
        assert j['back_href'].endswith('hal=2&per_halaman=50') and before==await fingerprint()
async def test_open_ambiguous_and_integrated_records_keep_whole_native(klien):
    await seed();await login(klien);ident=await exam('DIBUKA')
    assert (await klien.get(API+'?id=2')).json()['state']=='native'
    native=await klien.get('/timbangan/transaksi/2?mode=native')
    assert 'Menunggu Admin menutup pemeriksaan ini.' in native.text and 'data-tutup-pemeriksaan' not in native.text
    async with database.SessionLocal() as db:
        p=await db.get(TimbanganPemeriksaan,ident);p.status='SELESAI';await db.commit()
    for field,value in [('arah','MASUK'),('status_tiket','TERBUKA'),('pengiriman_pk_id',123),('pengiriman_snapshot',{}),('lintasan_transfer',{})]:
        async with database.SessionLocal() as db:
            t=await db.get(TimbanganTransaksi,2);old=getattr(t,field);setattr(t,field,value);await db.commit()
        j=(await klien.get(API+'?id=2')).json();assert j['state']=='native' and j['ticket'] is None
        async with database.SessionLocal() as db:
            t=await db.get(TimbanganTransaksi,2);setattr(t,field,old);await db.commit()
    await exam();assert (await klien.get(API+'?id=2')).json()['state']=='native'
async def test_scoped_rollback_and_unchanged_ordinary_detail(klien,monkeypatch):
    await seed();await exam();await login(klien)
    monkeypatch.setenv('TERAFLOW_REACT_DETAIL_PEMERIKSAAN','0');assert (await klien.get(API+'?id=2')).json()['state']=='native'
    normal=(await klien.get(API+'?id=1')).json();assert normal['contract']==3 and normal['ticket']['pemeriksaan'] is None
    monkeypatch.setenv('TERAFLOW_REACT_DETAIL_PEMERIKSAAN','1');monkeypatch.setenv('TERAFLOW_RUST_DETAIL_PEMERIKSAAN','0');assert (await klien.get(API+'?id=2')).json()['state']=='detail'
    monkeypatch.setenv('TERAFLOW_REACT_DETAIL_TRUK','0');assert (await klien.get(API+'?id=2')).json()['state']=='native'
async def test_canonical_close_changes_only_inspection_then_reader_is_fresh(klien):
    await seed();ident=await exam('DIBUKA');await login(klien,'wahid')
    async with database.SessionLocal() as db:weights=dao.serialize(await db.get(TimbanganTransaksi,2),'',[])
    assert (await klien.get(API+'?id=2')).json()['state']=='native'
    native=await klien.get('/timbangan/transaksi/2?mode=native');assert native.status_code==200 and 'data-tutup-pemeriksaan' in native.text
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='wahid'));p=await db.get(TimbanganPemeriksaan,ident)
        await service.selesaikan_pemeriksaan(db,akun=actor,lembar=p,langkah={'langkah_lapor':'PRIVATE-STEP-ONLY'},kategori_hasil='PERLU_TINDAK_LANJUT',catatan_resolusi='Tindak lanjut sintetis')
    before=await fingerprint();j=(await klien.get(API+'?id=2')).json();assert j['ticket']['pemeriksaan']['kategori_label']=='Perlu tindak lanjut manajemen'
    for key in dao.WEIGHTS:assert j['ticket'][key]==weights[key]
    assert before==await fingerprint()
async def test_scope_errors_and_codec_never_publish_internal_steps(klien):
    await seed();await exam();await login(klien)
    raw=await dao.native(2,3);raw['ticket']['pemeriksaan']['langkah_ulang_timbang']='PRIVATE-STEP-ONLY'
    with pytest.raises(ValueError):dao.codec(raw,2,3)
    assert (await klien.get(API+'?id=2',headers={'X-TeraFlow-Scope':'old'})).status_code==409
    for value in ('0','-1','x','2147483648'):assert (await klien.get(API,params={'id':value})).status_code==422
    klien.cookies.clear();r=await klien.get(API+'?id=2');assert r.status_code==401 and r.headers['cache-control']=='no-store'

async def test_matching_history_position_survives_v3_without_accepting_foreign_anchor(klien):
    await seed();await exam();await login(klien)
    back='/timbangan/transaksi?arah=BEBAS&cari=EXAM&per_halaman=10&hal=1#rh-tiket-2'
    j=(await klien.get(API,params={'id':2,'kembali':back})).json()
    assert j['back_href']==back
    from urllib.parse import urlsplit,parse_qs
    assert parse_qs(urlsplit(j['native_href']).query)['kembali']==[back]
    for value in (back.replace('#rh-tiket-2','#rh-tiket-3'),back.replace('#rh-tiket-2','#other'),back.replace('/timbangan/transaksi','//evil.invalid/timbangan/transaksi')):
        j=(await klien.get(API,params={'id':2,'kembali':value})).json();assert j['back_href']=='/timbangan/transaksi'
    old=(await klien.get('/timbangan/api/v2/detail',params={'id':2,'kembali':back})).json()
    assert old['state']=='native' and old['back_href']=='/timbangan/transaksi'
