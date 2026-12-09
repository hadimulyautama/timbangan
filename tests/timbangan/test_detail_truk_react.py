"""Batas migrasi baca truk; seluruh jalur penulis tetap Native."""
import json
from pathlib import Path
from decimal import Decimal
from datetime import timedelta
import pytest
from sqlalchemy import select
from test_web import app_uji,klien,login
from test_beranda_tiket import benih
from test_detail_react import fingerprint
from app import database
from app.timbangan import service
from app.timbangan.detail.persistence import dao
from app.timbangan.models import TimbanganTransaksi,TimbanganPemeriksaan,TimbanganAkun
from app.timbangan.db import sekarang
pytestmark=pytest.mark.asyncio
API='/timbangan/api/v2/detail'

async def seed():
    await benih(4,1)
    async with database.SessionLocal() as db:
        for ident in (1,2,4):
            t=await db.get(TimbanganTransaksi,ident);t.arah='BEBAS';t.jenis_kode='BEBAS'
        t=await db.get(TimbanganTransaksi,1);t.timbang1_kg=Decimal('15000.125')
        t=await db.get(TimbanganTransaksi,2);t.status_tiket='SELESAI';t.timbang1_kg=Decimal('15000.125');t.timbang2_kg=Decimal('5000.010');t.timbang2_waktu=sekarang();t.berat_bermuatan_kg=t.timbang1_kg;t.berat_kosong_kg=t.timbang2_kg;t.netto_timbangan_kg=Decimal('10000.115');t.total_tara_kg=Decimal('0.250');t.berat_barang_kg=Decimal('9999.865')
        t=await db.get(TimbanganTransaksi,4);t.cara_timbang='SEKALI';t.status_tiket='SELESAI';t.timbang1_kg=Decimal('50.135');t.netto_timbangan_kg=Decimal('50.135');t.total_tara_kg=Decimal('0.125');t.berat_barang_kg=Decimal('50.010')
        await db.commit()

async def test_contract_v2_reads_truck_v1_remains_native_and_partai_unchanged(klien):
    await seed();await login(klien)
    before=await fingerprint()
    from jsonschema import Draft202012Validator
    spec=json.loads((Path(__file__).resolve().parents[2]/'contracts/openapi/detail-v2.json').read_text());validate=Draft202012Validator({'$ref':'#/components/schemas/Detail','components':spec['components']})
    for ident in (1,2,3,4,5):
        old=(await klien.get('/timbangan/api/v1/detail',params={'id':ident,'kembali':'/timbangan/transaksi?hal=2&per_halaman=50&cari=fixture'})).json()
        r=await klien.get(API,params={'id':ident,'kembali':'/timbangan/transaksi?hal=2&per_halaman=50&cari=fixture'});assert r.status_code==200
        j=r.json();validate.validate(j);assert j['contract']==2 and j['state']==('native' if ident==3 else 'detail')
        assert j['back_href']=='/timbangan/transaksi?hal=2&per_halaman=50&cari=fixture'
        assert old['state']==('detail' if ident==5 else 'native') and old['contract']==1
        if ident==5:assert {**j,'contract':1}==old
        if ident==1:
            assert j['ticket']['timbang1_kg']=='15000.125' and j['ticket']['berat_barang_kg'] is None
            assert next(a['href'] for a in j['actions'] if a['label']=='Lanjutkan timbang kedua').startswith('/timbangan/tiket/1?')
        if ident==2:assert j['ticket']['timbang2_kg']=='5000.010' and j['ticket']['berat_barang_kg']=='9999.865'
        if ident==4:assert j['ticket']['timbang2_kg'] is None and j['ticket']['cara_timbang']=='SEKALI'
    assert before==await fingerprint()

async def test_integrated_directions_inspection_flags_and_scope_stay_closed(klien,monkeypatch):
    await seed();await login(klien)
    for key in ('pengiriman_snapshot','lintasan_transfer','pengiriman_pk_id','arah'):
        async with database.SessionLocal() as db:
            t=await db.get(TimbanganTransaksi,1);old=getattr(t,key);setattr(t,key,'KELUAR' if key=='arah' else 42 if key=='pengiriman_pk_id' else {});await db.commit()
        j=(await klien.get(API+'?id=1')).json();assert j['state']=='native' and j['ticket'] is None
        async with database.SessionLocal() as db:
            t=await db.get(TimbanganTransaksi,1);setattr(t,key,old);await db.commit()
    async with database.SessionLocal() as db:db.add(TimbanganPemeriksaan(transaksi_id=1,status='DIBUKA'));await db.commit()
    assert (await klien.get(API+'?id=1')).json()['state']=='native'
    monkeypatch.setenv('TERAFLOW_REACT_DETAIL_TRUK','0');assert (await klien.get(API+'?id=2')).json()['state']=='native'
    assert (await klien.get(API+'?id=5')).json()['state']=='detail'
    assert (await klien.get(API+'?id=2',headers={'X-TeraFlow-Scope':'stale'})).status_code==409
    for v in ('','-1','0','x','2147483648'):assert (await klien.get(API,params={'id':v})).status_code==422
    assert (await klien.get(API+'?id=2147483647')).status_code==404
    klien.cookies.clear();r=await klien.get(API+'?id=2');assert r.status_code==401 and r.headers['cache-control']=='no-store'

async def test_native_second_weigh_then_read_uses_official_result_once(klien):
    await login(klien)
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'))
        t=await service.simpan_timbang_pertama(db,akun=actor,data=service.InputTimbang(kode='TRUK-FRESH-UJI',arah='BEBAS',jenis_kode='BEBAS',cara_timbang='DUA_KALI',berat_kg=15000.125,supplier_id=1,nomor_polisi='W 1234 UI',nama_sopir='Slamet',muatan=[service.InputMuatan(jenis_kode='BEBAS',jumlah_karung=2,tara_per_karung_kg=0.1254)]));ident=t.id
    before=(await klien.get(API,params={'id':ident})).json()['ticket'];assert before['berat_barang_kg'] is None
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'))
        t=await service.simpan_timbang_kedua(db,akun=actor,kode='TRUK-FRESH-UJI',berat_kg=5000.01)
        official=dao.serialize(t,'Pihak',[])
    after=(await klien.get(API,params={'id':ident})).json()['ticket']
    for key in dao.WEIGHTS:assert after[key]==official[key]
    assert after['status_tiket']=='SELESAI' and after['timbang2_kg']=='5000.010'

    for number,weight in enumerate((5000.02,5000.03),1):
        async with database.SessionLocal() as db:
            actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='wahid'));t=await db.get(TimbanganTransaksi,ident)
            t=await service.koreksi_transaksi(db,akun=actor,trx=t,perubahan={'timbang2_kg':weight},versi=service.versi_tiket(t),alasan=f'Koreksi sintetis {number}')
            official=dao.serialize(t,'Pihak',[])
        state=await fingerprint();j=(await klien.get(API,params={'id':ident})).json()['ticket']
        for key in dao.WEIGHTS:assert j[key]==official[key]
        assert j['jumlah_revisi']==number and state==await fingerprint()
    async with database.SessionLocal() as db:
        actor=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='wahid'));t=await db.get(TimbanganTransaksi,ident)
        await service.void_transaksi(db,akun=actor,trx=t,alasan='Pembatalan sintetis')
    j=(await klien.get(API,params={'id':ident})).json();assert j['ticket']['status_transaksi']=='VOID' and not any(a['label']=='Cetak dan bagikan' for a in j['actions'])

async def test_native_second_form_back_preserves_filtered_origin_without_changing_post(klien):
    await seed();await login(klien)
    from html.parser import HTMLParser
    class Links(HTMLParser):
        def __init__(self):super().__init__();self.links=[];self.forms=[];self.backs={}
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=='a':
                self.links.append(a.get('href'))
                for c in ('pd-back-mobile','pd-desktop-back'):
                    if c in a.get('class','').split():self.backs[c]=a.get('href')
            if tag=='form':self.forms.append(a)
    back='/timbangan/transaksi?hal=2&per_halaman=10&cari=TRUK'
    r=await klien.get('/timbangan/tiket/1',params={'kembali':back});assert r.status_code==200
    p=Links();p.feed(r.text)
    assert p.backs=={'pd-back-mobile':back,'pd-desktop-back':back}
    assert any(f.get('method')=='post' and f.get('action')=='/timbangan/tiket/1' for f in p.forms)

async def test_native_back_does_not_accept_external_target_or_change_other_directions(klien):
    await seed();await login(klien)
    from html.parser import HTMLParser
    class Backs(HTMLParser):
        def __init__(self):super().__init__();self.values=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=='a' and any(c in a.get('class','').split() for c in ('pd-back-mobile','pd-desktop-back')):self.values.append(a.get('href'))
    for ident,params,expected in [(1,{},'/timbangan/tiket'),(1,{'kembali':'//evil.invalid/x'},'/timbangan/transaksi'),(1,{'kembali':'javascript:alert(1)'},'/timbangan/transaksi'),(3,{'kembali':'/timbangan/transaksi?hal=2'},'/timbangan/tiket')]:
        r=await klien.get('/timbangan/tiket/'+str(ident),params=params);assert r.status_code==200
        p=Backs();p.feed(r.text);assert p.values==[expected,expected]
