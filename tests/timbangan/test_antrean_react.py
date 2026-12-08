"""Read-only incremental migration: auth/contract/native fallback and limits."""
import json
from pathlib import Path
import pytest
from sqlalchemy import select
from test_web import app_uji,klien,login,SANDI
from test_beranda_tiket import benih
from app import database
from app.timbangan.models import TimbanganTransaksi,TimbanganAkun,ROLE_SUPERADMIN
from app.timbangan.security import hash_sandi
from app.timbangan.antrean.business.services import Actor,Filter,FilterTidakSah,SesiBerubah,tujuan_kembali
from app.timbangan.antrean.business import use_cases
from app.timbangan.antrean.persistence import dao
pytestmark=pytest.mark.asyncio
API='/timbangan/api/v1/antrean'

async def test_limits_filter_page_back_and_no_writes(klien):
    await benih(2,45)
    await login(klien,'budi')
    async with database.SessionLocal() as db:
        before=[(x.id,x.timbang1_kg,x.status_tiket,x.status_transaksi) for x in await db.scalars(select(TimbanganTransaksi).order_by(TimbanganTransaksi.id))]
    ctx=await klien.get(API+'/konteks');assert ctx.status_code==200
    scope=ctx.json()['scope'];assert scope and 'no-store' in ctx.headers['cache-control']
    ids=[]
    for size in (10,20,50,100):
        r=await klien.get(API+f'/partai?batas={size}',headers={'X-TeraFlow-Scope':scope})
        assert r.status_code==200;rj=r.json()
        assert r.headers['x-teraflow-antrean-reader']=='native'
        assert (rj['total'],rj['partai'],rj['truk'])==(45,45,2)
        assert len(rj['baris'])==min(size,45)
        assert rj['ukuran']==size and rj['halaman']==1 and rj['scope']==scope
        assert all(isinstance(b['berat_kg'],str) and b['jenis'] for b in rj['baris'])
    for page in (1,2,3):
        j=(await klien.get(API+f'/partai?halaman={page}')).json()
        ids.extend(b['id'] for b in j['baris'])
    assert len(ids)==45 and len(set(ids))==45
    from app.timbangan import service
    async with database.SessionLocal() as db:
        expected=await service.halaman_antrean(db,'partai',batas=100)
        assert ids==[b.trx.id for b in expected]
    j=(await klien.get(API+'/partai?halaman=999')).json();assert j['halaman']==3 and len(j['baris'])==5
    j=(await klien.get(API+'/partai?q=UJI-0046')).json();assert j['total']==1 and j['partai']==45
    j=(await klien.get(API+'/partai?q=no-such-fixture')).json();assert j['total']==0 and j['baris']==[]
    for bad in ('batas=40','batas=-1','batas=wat','halaman=0','halaman=2147483648','halaman=x','q='+'a'*201):
        r=await klien.get(API+'/partai?'+bad);assert r.status_code==422 and r.json()['code']=='INVALID_FILTER'
    bad=await klien.get(API+'/partai',headers={'X-TeraFlow-Scope':'old-session'});assert bad.status_code==409 and 'baris' not in bad.json()
    dest='/timbangan/tiket?tab=partai&batas=20&halaman=2&q=a%26b&posisi=3'
    r=await klien.get('/timbangan/partai/3',params={'kembali':dest});assert r.status_code==200
    assert 'halaman=2' in r.text and 'posisi=3' in r.text
    async with database.SessionLocal() as db:
        after=[(x.id,x.timbang1_kg,x.status_tiket,x.status_transaksi) for x in await db.scalars(select(TimbanganTransaksi).order_by(TimbanganTransaksi.id))]
    assert before==after

async def test_fresh_auth_scope_roles_and_revocation(klien):
    await benih(0,3)
    async with database.SessionLocal() as db:
        db.add(TimbanganAkun(username='root-fixture',nama='Root Fixture',role=ROLE_SUPERADMIN,password_hash=hash_sandi(SANDI),perangkat_kode='RF'))
        await db.commit()
    klien.cookies.clear();r=await klien.get(API+'/partai');assert r.status_code==401 and not r.is_redirect
    scopes=[]
    for name in ('budi','wahid','root-fixture'):
        await login(klien,name)
        j=(await klien.get(API+'/konteks')).json();scopes.append(j['scope'])
        assert len((await klien.get(API+'/partai')).json()['baris'])==3
        assert any(n['label']=='Laporan' for n in j['navigasi'])==(name!='budi')
    assert len(set(scopes))==3
    await login(klien,'budi')
    async with database.SessionLocal() as db:
        u=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'));u.status='nonaktif';await db.commit()
    assert (await klien.get(API+'/partai')).status_code==401

async def test_rpc_invalid_response_and_source_drift_fall_back(klien,monkeypatch):
    await benih(0,3);await login(klien,'budi')
    assert dao.sumber_cocok()
    monkeypatch.setattr(dao,'_SOURCE_HASHES',{'models.py':'wrong'});dao.sumber_cocok.cache_clear()
    assert not dao.sumber_cocok()
    r=await klien.get(API+'/partai');assert r.status_code==200 and r.headers['x-teraflow-antrean-reader']=='native'
    dao.sumber_cocok.cache_clear()
    for data in ({}, {'total':1,'truk':0,'partai':1,'halaman':1,'ukuran':20,'baris':[]}):
        with pytest.raises(ValueError):dao._codec(data,Filter())

async def test_business_checks_before_repository():
    class Never:
        async def daftar(self,*args):raise AssertionError('repository should not be reached')
    with pytest.raises(PermissionError):await use_cases.daftar(Never(),None,Filter(),scope='x',expected_scope=None)
    with pytest.raises(FilterTidakSah):await use_cases.daftar(Never(),object(),Filter(1,40),scope='x',expected_scope=None)
    with pytest.raises(SesiBerubah):await use_cases.daftar(Never(),object(),Filter(),scope='x',expected_scope='y')
    for address in ('//[','http://[', '//evil/x','https://evil/timbangan/tiket?tab=partai','/timbangan/keluar','/timbangan/tiket?tab=truk','/timbangan/tiket?tab=partai&batas=40'):
        assert tujuan_kembali(address)=='/timbangan/tiket?tab=partai'
    assert 'q=a%26b' in tujuan_kembali('/timbangan/tiket?tab=partai&q=a%26b')

async def test_layer_dependencies_and_contract():
    root=Path(__file__).resolve().parents[2]
    for sub in ('app/timbangan/antrean','backend/src'):
        for p in (root/sub/'business').rglob('*'):
            if p.suffix not in ('.py','.rs'):continue
            text=p.read_text()
            assert not any(x in text for x in ('from fastapi','sqlalchemy','laravel::','sqlx::','persistence::'))
        for p in (root/sub/'presentation').rglob('*'):
            if not p.is_file() or p.suffix not in ('.py','.rs') or 'controllers' not in str(p):continue
            text=p.read_text();assert 'persistence' not in text and 'dao' not in text
    assert (root/'backend/src/presentation/controllers/antrean.rs').is_file()
    assert (root/'backend/src/business/use_cases/antrean.rs').is_file()
    assert (root/'backend/src/persistence/dao/antrean.rs').is_file()
    d=json.loads((root/'contracts/openapi/antrean-v1.json').read_text());assert d['openapi']=='3.1.0'
    assert set(d['paths'])=={'/konteks','/partai'}
    assert all(set(p)=={'get'} for p in d['paths'].values())

async def test_react_shell_does_not_wait_for_legacy_queue_counts(klien,monkeypatch,tmp_path):
    from app.timbangan.antrean.presentation import controllers
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    (tmp_path/'index.html').write_text('<!doctype html><main id="fixture-react-shell">Tiket Aktif</main>')
    monkeypatch.setattr(controllers,'DIST',tmp_path);monkeypatch.setenv('TERAFLOW_REACT_ANTREAN','1')
    await login(klien,'budi');statements=[]
    def capture(conn,cursor,statement,*args):statements.append(statement)
    event.listen(Engine,'before_cursor_execute',capture)
    try:r=await klien.get('/timbangan/tiket?tab=partai')
    finally:event.remove(Engine,'before_cursor_execute',capture)
    assert r.status_code==200 and r.headers['x-teraflow-frontend']=='react-antrean-v1'
    assert not any('timbangan_transaksi' in sql.lower() for sql in statements)
    klien.cookies.clear();assert (await klien.get('/timbangan/tiket?tab=partai',follow_redirects=False)).status_code==303

async def test_native_work_fallback_retains_chosen_limit_and_navigation(klien):
    await benih(0,45);await login(klien,'budi')
    for size in (10,20,50,100):
        r=await klien.get(f'/timbangan/tiket?tab=partai&mode=native&batas={size}')
        assert r.status_code==200 and 'x-teraflow-frontend' not in r.headers
        assert r.text.count('class="tf-ticket"')==min(size,45)
        assert f'value="{size}" selected' in r.text
        if size<45:assert 'mode=native' in r.text and f'batas={size}' in r.text
    r=await klien.get('/timbangan/tiket?tab=partai&mode=native&batas=40')
    assert r.text.count('class="tf-ticket"')==20
