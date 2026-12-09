"""Read-only Rekap contract and canonical regression on disposable fixtures."""
import copy,csv,io,json
from datetime import date,timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
import pytest
from sqlalchemy import select
from jsonschema import Draft202012Validator,FormatChecker
from test_web import app_uji,klien,login  # noqa:F401
from data_laporan import isi_laporan
from test_riwayat import snapshot
from app import database
from app.timbangan import service
from app.timbangan.db import hari_ini,sekarang
from app.timbangan.models import TimbanganTransaksi,TimbanganAkun
from app.timbangan.rekap.business.services import Periode,FilterTidakSah,SesiBerubah
from app.timbangan.rekap.business import use_cases
from app.timbangan.rekap.persistence import dao

BASE='/timbangan/api/v1/rekap'
SPEC=json.loads((Path(__file__).parents[2]/'contracts/openapi/rekap-v1.json').read_text())
def valid(data,name):
    doc={**SPEC,'$ref':'#/components/schemas/'+name}
    Draft202012Validator(doc,format_checker=FormatChecker()).validate(data)

@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv('TERAFLOW_RUST_REKAP','0')

async def seed(klien):
    ids,_=await isi_laporan(database.SessionLocal);await login(klien,'wahid');return ids

async def test_summary_matches_canonical_and_global_is_separate(klien):
    await seed(klien)
    ctx=(await klien.get(BASE+'/konteks')).json();valid(ctx,'Context')
    r=await klien.get(BASE);assert r.status_code==200 and r.headers['x-teraflow-rekap-reader']=='native'
    data=r.json();valid(data,'Report');s=data['ringkasan']
    assert (s['jumlah'],s['tiket_terbuka'],s['perlu_periksa'])==(13,6,4)
    assert (s['masuk_kg'],s['keluar_kg'],s['total_barang_kg'])==('1250.000','800.000','2050.000')
    assert s['jumlah_pemeriksaan_terbuka']==3
    old=(await klien.get(BASE,params={'dari':'1999-01-01','sampai':'1999-01-01'})).json()['ringkasan']
    assert old['jumlah']==0 and old['jumlah_pemeriksaan_terbuka']==3
    assert 'no-store' in r.headers['cache-control']

@pytest.mark.parametrize('who,status',[('budi',403),('miftah',403),(None,401)])
async def test_admin_boundary_returns_json_without_report(klien,who,status):
    if who:await login(klien,who)
    for path in [BASE,BASE+'/konteks',BASE+'/selisih']:
        r=await klien.get(path);assert r.status_code==status
        valid(r.json(),'Error');assert 'ringkasan' not in r.json() and 'baris' not in r.json()
        assert 'no-store' in r.headers['cache-control']

async def test_scope_change_does_not_read_data(klien,monkeypatch):
    await seed(klien)
    async def no_read(*a,**k):raise AssertionError('Repository reached after scope mismatch')
    monkeypatch.setattr(dao,'native',no_read);monkeypatch.setattr(dao,'daftar',no_read)
    for path in [BASE,BASE+'/selisih']:
        r=await klien.get(path,headers={'X-TeraFlow-Scope':'old-company-session'});assert r.status_code==409

@pytest.mark.parametrize('size',[10,20,50,100])
async def test_server_page_boundary_ties_and_all_results(size,klien):
    ids=await seed(klien)
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun.id).order_by(TimbanganAkun.id))
        for n in range(47):db.add(TimbanganTransaksi(kode='PAGE-'+str(n),tanggal=hari_ini(),arah='MASUK',jenis_kode='GABAH_BASAH',pihak_nama='Pihak sintetis',timbang1_kg=10,timbang1_waktu=sekarang(),timbang1_petugas_id=actor,status_tiket='TERBUKA',status_transaksi='AKTIF',status_kontrol='INVESTIGASI'))
        await db.commit()
    r=await klien.get(BASE+'/selisih',params={'batas':size});data=r.json();valid(data,'Page')
    assert data['total']==51 and len(data['baris'])==min(size,51)
    seq=[row['id'] for row in data['baris']];assert seq==sorted(seq,reverse=True)
    following=(await klien.get(BASE+'/selisih',params={'batas':size,'halaman':2})).json()
    if size<51:assert not set(seq)&{row['id'] for row in following['baris']}
    last=(await klien.get(BASE+'/selisih',params={'batas':size,'halaman':999})).json()
    assert last['halaman']==max(1,(51+size-1)//size)
    empty=(await klien.get(BASE+'/selisih',params={'dari':'1999-01-01','sampai':'1999-01-02','batas':size,'halaman':9})).json()
    assert empty['baris']==[] and empty['total']==0 and empty['halaman']==1

@pytest.mark.parametrize('query',[{'batas':0},{'batas':25},{'batas':'all'},{'halaman':0},{'halaman':-1},{'halaman':'1.5'},{'halaman':2**32}])
async def test_invalid_paging_cannot_load_archive(klien,query):
    await login(klien,'wahid');r=await klien.get(BASE+'/selisih',params=query)
    assert r.status_code==422;valid(r.json(),'Error')

async def test_csv_and_business_snapshot_unchanged_by_all_report_gets(klien):
    await seed(klien)
    before=await snapshot();csv_before=await klien.get('/timbangan/ekspor.csv')
    for path in [BASE,BASE+'/selisih',BASE+'/konteks']:
        assert (await klien.get(path)).status_code==200
    after=await snapshot();assert after==before
    assert (await klien.get('/timbangan/ekspor.csv')).content==csv_before.content
    assert len(list(csv.DictReader(io.StringIO(csv_before.text))))==13

async def test_dates_keep_existing_reset_and_reversed_range(klien):
    await seed(klien)
    r=(await klien.get(BASE,params={'dari':'bad','sampai':'2000-01-01'})).json()
    assert r['filter']=={'dari':str(hari_ini()-timedelta(days=30)),'sampai':str(hari_ini())}
    r=(await klien.get(BASE,params={'dari':'2099-01-01','sampai':'2000-01-01'})).json()
    assert r['ringkasan']['jumlah']==0 and r['ringkasan']['jumlah_pemeriksaan_terbuka']==3

async def test_read_failure_is_503_not_empty_summary(klien,monkeypatch):
    from sqlalchemy.exc import OperationalError
    await login(klien,'wahid')
    async def fail(*a):raise OperationalError('synthetic',{},Exception('fixture'))
    monkeypatch.setattr(dao,'native',fail)
    r=await klien.get(BASE);assert r.status_code==503 and 'ringkasan' not in r.json()

def test_codec_rejects_partial_bool_nonfinite_and_wrong_totals():
    raw={**{k:0 for k in dao.COUNTS},**{k:'0.000' for k in dao.WEIGHTS}}
    assert dao.codec(raw)==raw
    for key,value in [('jumlah',True),('masuk_kg','NaN'),('total_barang_kg','1.000'),('masuk_kg',0)]:
        bad={**raw,key:value}
        with pytest.raises((ValueError,ArithmeticError)):dao.codec(bad)
    bad=copy.copy(raw);bad.pop('jumlah')
    with pytest.raises(ValueError):dao.codec(bad)
    big={**raw,'masuk_kg':'100000000000000.001','total_barang_kg':'100000000000000.001'}
    with pytest.raises(ValueError):dao.codec(big)

async def test_domain_denies_before_repository():
    class Never:
        async def ringkasan(self,*a):raise AssertionError('repo')
        async def selisih(self,*a):raise AssertionError('repo')
    actor=SimpleNamespace(role='PETUGAS',is_admin=False)
    with pytest.raises(PermissionError):await use_cases.baca(Never(),actor,Periode(date.today(),date.today()),scope='a')
    actor=SimpleNamespace(role='ADMIN',is_admin=True)
    with pytest.raises(SesiBerubah):await use_cases.baca(Never(),actor,Periode(date.today(),date.today()),scope='a',expected='b')

async def test_rekap_shell_first_paint_and_full_native_fallback(klien,monkeypatch,tmp_path):
    from app.timbangan.rekap.presentation import controllers
    (tmp_path/'index.html').write_text('<title>Partai kecil · TeraFlow</title><main><h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p></main><noscript><a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a></noscript>')
    monkeypatch.setattr(controllers,'DIST',tmp_path)
    await seed(klien)
    monkeypatch.setenv('TERAFLOW_REACT_REKAP','1')
    r=await klien.get('/timbangan/laporan',params={'dari':'2026-01-01','sampai':'2026-02-01'})
    assert r.headers['x-teraflow-frontend']=='react-rekap-v1'
    assert 'Memuat Rekap' in r.text and 'Memuat daftar Partai' not in r.text
    assert 'mode=native' in r.text and 'dari=2026-01-01' in r.text
    native=await klien.get('/timbangan/laporan?mode=native')
    assert 'data-ringkasan="jumlah"' in native.text
    for tab in ('pemeriksaan','pemantauan'):
        r=await klien.get('/timbangan/laporan',params={'tab':tab})
        assert 'x-teraflow-frontend' not in r.headers
