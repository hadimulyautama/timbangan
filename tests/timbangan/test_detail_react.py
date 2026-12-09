"""The detail migration is read-only; retained action handlers remain canonical."""
import hashlib,json
from datetime import timedelta
from pathlib import Path
import pytest
from sqlalchemy import select,event
from sqlalchemy.engine import Engine
from test_web import app_uji,klien,login,SANDI
from test_beranda_tiket import benih
from app import database
from app.timbangan import service
from app.timbangan.models import TimbanganTransaksi,TimbanganPenimbangan,TimbanganAkun,TimbanganPemeriksaan,TimbanganCetak,ROLE_SUPERADMIN
from app.timbangan.security import hash_sandi
from app.timbangan.detail.persistence import dao
from app.timbangan.detail.business.services import kembali,baca
from app.timbangan.antrean.business.services import SesiBerubah
from app.timbangan.db import sekarang
pytestmark=pytest.mark.asyncio
API='/timbangan/api/v1/detail'

async def fingerprint():
    async with database.SessionLocal() as db:
        values=[]
        for model in (TimbanganTransaksi,TimbanganPenimbangan,TimbanganPemeriksaan,TimbanganCetak):
            for row in await db.scalars(select(model).order_by(model.id)):
                values.append({c.name:str(getattr(row,c.name)) for c in model.__table__.columns})
        return hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()

async def test_snapshot_readback_complete_and_no_writes(klien):
    await benih(1,3);await login(klien,'budi')
    async with database.SessionLocal() as db:
        t=await db.get(TimbanganTransaksi,2);t.catatan='<script>fixture</script>\nbaris kedua';t.jumlah_revisi=2
        db.add(TimbanganPenimbangan(transaksi_id=2,urutan=2,berat_kg='0.010',waktu=sekarang(),catatan='Pecahan'))
        t.timbang1_kg='12.355';await db.commit()
    before=await fingerprint();sql=[]
    def capture(conn,cursor,s,*args):sql.append(s)
    event.listen(Engine,'before_cursor_execute',capture)
    try:
        ctx=(await klien.get('/timbangan/api/v1/antrean/konteks')).json()
        r=await klien.get(API+'?id=2',headers={'X-TeraFlow-Scope':ctx['scope']})
    finally:event.remove(Engine,'before_cursor_execute',capture)
    assert r.status_code==200 and r.headers['x-teraflow-detail-reader']=='native'
    assert 'no-store' in r.headers['cache-control']
    j=r.json();t=j['ticket'];assert j['state']=='detail' and t['id']==2 and t['timbang1_kg']=='12.355'
    assert len(t['langkah'])==2 and t['langkah'][1]['berat_kg']=='0.010' and t['jumlah_revisi']==2
    assert t['catatan'].startswith('<script>') and t['jenis']
    assert t['berat_barang_kg'] is None and t['timbang2_kg'] is None
    assert before==await fingerprint()
    assert not any(s.lstrip().lower().startswith(('insert','update','delete')) for s in sql)
    spec=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/detail-v1.json').read_text())
    from jsonschema import Draft202012Validator
    Draft202012Validator({'$ref':'#/components/schemas/Detail','components':spec['components']}).validate(j)

async def test_missing_integration_and_session_fail_closed(klien):
    await benih(1,2);await login(klien,'budi')
    assert (await klien.get(API+'?id=1')).json()['state']=='native'
    for state in ('snapshot','transfer','pk','inspection'):
        async with database.SessionLocal() as db:
            t=await db.get(TimbanganTransaksi,2)
            t.pengiriman_snapshot={} if state=='snapshot' else None
            t.lintasan_transfer={} if state=='transfer' else None
            t.pengiriman_pk_id=333 if state=='pk' else None
            if state=='inspection':db.add(TimbanganPemeriksaan(transaksi_id=2,status='DIBUKA'))
            await db.commit()
        j=(await klien.get(API+'?id=2')).json();assert j['state']=='native' and j['ticket'] is None
    assert (await klien.get(API+'?id=999')).status_code==404
    for value in ('','x','0','-1','2147483648'):
        r=await klien.get(API,params={'id':value});assert r.status_code==422 and 'ticket' not in r.json()
    assert (await klien.get(API+'?id=3',headers={'X-TeraFlow-Scope':'old'})).status_code==409
    klien.cookies.clear();assert (await klien.get(API+'?id=3')).status_code==401

async def test_actions_match_original_policy_all_states_roles(klien):
    await benih(0,1)
    async with database.SessionLocal() as db:
        db.add(TimbanganAkun(username='root-fixture',nama='Root',role=ROLE_SUPERADMIN,password_hash=hash_sandi(SANDI),perangkat_kode='RF'))
        await db.commit()
    for status,void,locked in [('TERBUKA',False,False),('SELESAI',False,False),('SELESAI',False,True),('DITUTUP_PAKSA',False,False),('SELESAI',True,False)]:
        async with database.SessionLocal() as db:
            t=await db.get(TimbanganTransaksi,1);t.status_tiket=status;t.status_transaksi='VOID' if void else 'AKTIF';t.terkunci=locked;t.created_at=sekarang()-timedelta(hours=100);await db.commit()
        for username in ('budi','wahid','root-fixture'):
            await login(klien,username)
            j=(await klien.get(API+'?id=1')).json();labels=[a['label'] for a in j['actions']]
            async with database.SessionLocal() as db:
                actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username==username));t=await db.get(TimbanganTransaksi,1)
                settings=await service.setelan.semua(db)
                can,reason=service.boleh_mengubah(t,actor,settings['jam_kunci_otomatis'])
                assert ('Koreksi' in labels)==can and j['lock_reason']==reason
                assert ('Lanjutkan partai' in labels)==(status=='TERBUKA' and not void)
                assert ('Tindakan lainnya' in labels)==((service.boleh_membatalkan(actor,t) and t.status_transaksi!='VOID') or actor.is_super)
            if void and username=='wahid':
                native=await klien.get('/timbangan/transaksi/1?mode=native')
                assert 'action="/timbangan/transaksi/1/batal"' not in native.text
                assert 'action="/timbangan/transaksi/1/hapus"' not in native.text

async def test_shell_early_and_native_action_escape(klien,monkeypatch,tmp_path):
    from app.timbangan.detail.presentation import controllers
    (tmp_path/'index.html').write_text('<main id="detail-shell">Detail Tiket</main>')
    monkeypatch.setattr(controllers,'DIST',tmp_path)
    await benih(0,1);await login(klien,'budi');sql=[]
    def collect(conn,cursor,s,*args):sql.append(s)
    event.listen(Engine,'before_cursor_execute',collect)
    try:r=await klien.get('/timbangan/transaksi/1')
    finally:event.remove(Engine,'before_cursor_execute',collect)
    assert r.status_code==200 and r.headers['x-teraflow-frontend']=='react-detail-v1'
    assert not any('timbangan_transaksi' in s for s in sql)
    for extra in ('mode=native','ok=fixture','err=fixture'):
        r=await klien.get('/timbangan/transaksi/1?'+extra)
        assert r.status_code==200 and 'x-teraflow-frontend' not in r.headers and 'data-tindakan-sumber' in r.text
    klien.cookies.clear();assert (await klien.get('/timbangan/transaksi/1',follow_redirects=False)).status_code==303

async def test_source_gate_and_rpc_codec():
    assert dao.sumber_cocok()
    for j in ({},{'state':'native','ticket':{}},{'state':'detail','ticket':{}}):
        with pytest.raises(ValueError):dao.codec(j,1)
    assert dao.codec({'state':'missing','ticket':None},1)['state']=='missing'
    class Never:
        async def baca(self,*a):raise AssertionError('must not read')
    with pytest.raises(PermissionError):await baca(Never(),None,1,'x',None)
    with pytest.raises(ValueError):await baca(Never(),object(),0,'x',None)
    with pytest.raises(SesiBerubah):await baca(Never(),object(),1,'x','y')
    for value in ('//evil','https://evil/timbangan/transaksi','/\\evil','/timbangan/transaksi\r\nX: bad'):
        assert kembali(value)=='/timbangan/transaksi'
    back='/timbangan/transaksi?q=Pihak+Uji&batas=50&halaman=2&posisi=1'
    assert kembali(back)==back

async def test_future_domain_source_uses_whole_native_page(klien,monkeypatch):
    await benih(0,1);await login(klien,'budi')
    monkeypatch.setattr(dao,'sumber_cocok',lambda:False)
    j=(await klien.get(API+'?id=1')).json()
    assert j['state']=='native' and j['ticket'] is None and j['actions']==[]
    r=await klien.get(j['native_href']);assert r.status_code==200 and 'data-tindakan-sumber' in r.text

async def test_read_after_native_append_and_close_keeps_official_numbers(klien):
    await login(klien,'budi')
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'))
        t=await service.simpan_timbang_pertama(db,akun=actor,data=service.InputTimbang(kode='DETAIL-FRESH-UJI',supplier_id=1,arah='BEBAS',jenis_kode='BEBAS',cara_timbang='PARTAI',berat_kg=50.125,muatan=[service.InputMuatan(jenis_kode='BEBAS',jumlah_karung=1,tara_per_karung_kg=0.1234,berat_acuan_kg=50.135)]))
        ident=t.id
    before=(await klien.get(API,params={'id':ident})).json()['ticket'];assert before['timbang1_kg']=='50.125'
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'))
        await service.tambah_penimbangan(db,akun=actor,kode='DETAIL-FRESH-UJI',berat_kg=0.01,kunci='detail-fixture-append')
    appended=(await klien.get(API,params={'id':ident})).json()['ticket']
    assert appended['timbang1_kg']=='50.135' and len(appended['langkah'])==2 and appended['berat_barang_kg'] is None
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'))
        t=await service.selesaikan_partai(db,akun=actor,kode='DETAIL-FRESH-UJI',jumlah_karung=1)
        official=dao.serialize(t,'Pihak sintetis',[])
    after=(await klien.get(API,params={'id':ident})).json()['ticket']
    for key in dao.WEIGHTS:assert after[key]==official[key]
    assert after['status_tiket']=='SELESAI' and after['jumlah_karung']==1
