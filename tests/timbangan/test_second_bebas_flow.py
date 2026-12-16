"""Owned synthetic free-weighing fixtures, real Native entry points and writer."""
import json
from datetime import timedelta
from types import SimpleNamespace as N
import pytest
from sqlalchemy import select,func
from test_web import app_uji,klien,login
from app import database
from app.models import Pelanggan
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganKiriman
from app.timbangan.timbang_kedua.business import services

def enable(monkeypatch):
 for k in ('TERAFLOW_REACT_TIMBANG_KEDUA','TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS','TERAFLOW_REACT_OPERATOR'):monkeypatch.setenv(k,'1')

async def ticket(client):
 await login(client)
 r=await client.post('/timbangan/timbang/BEBAS',data=dict(kunci='bebas-first-synthetic',supplier_id='1',berat_kg='15.000',nomor_polisi='W 124 UJ',nama_sopir='Sopir bebas sintetis',jumlah_karung='200',tara_per_karung_kg='0.1234',tara_lain_kg='7.5',berat_acuan_kg='1234',nomor_acuan='ACUAN-HISTORIS'))
 assert r.status_code==200,r.text
 async with database.SessionLocal()as db:
  t=await db.scalar(select(TimbanganTransaksi).where(TimbanganTransaksi.nomor_polisi=='W 124 UJ'));assert t and t.arah=='BEBAS' and not t.jasa and t.pelanggan_id==1 and t.supplier_id is None
  t.timbang1_waktu-=timedelta(minutes=5);await db.commit();return t.id

async def test_free_ticket_preview_native_save_replay_detail_and_stored_references(klien,monkeypatch):
 enable(monkeypatch);tid=await ticket(klien);path=f'/timbangan/tiket/{tid}'
 active=await klien.get('/timbangan/tiket?kegiatan=BEBAS');assert active.headers['x-teraflow-frontend']=='react-operator-v1'
 assert path in (await klien.get('/timbangan/tiket?kegiatan=BEBAS&mode=native')).text
 d=(await klien.get(f'/timbangan/api/v1/timbang-kedua/{tid}')).json();f=d['formulir'];assert f['arah']=='BEBAS' and not f['jasa'] and f['pihak']=='Toko Uji' and f['values']['tara_per_karung_kg']=='0.1234'
 native=(await klien.get(path+'?mode=native')).text;assert 'name="berat_acuan_kg"' not in native and 'name="nomor_acuan"' not in native
 assert (await klien.get(path)).headers['x-teraflow-frontend']=='react-timbang-kedua-v1'
 origin='/timbangan/transaksi?arah=BEBAS&q=UJI'
 assert (await klien.get(f'/timbangan/api/v1/timbang-kedua/{tid}',params={'kembali':origin})).json()['formulir']['back_href']==origin
 raw=dict(berat_kg='5.000',jumlah_karung='200',tara_per_karung_kg='0.1234')
 r=await klien.post(path+'/pratinjau',data=raw,headers={'X-TeraFlow-Scope':d['scope']});assert r.status_code==200 and r.json()['tersedia'];assert r.json()['pembanding'] is True
 async with database.SessionLocal()as db:
  t=await db.get(TimbanganTransaksi,tid);assert t.timbang2_kg is None and await db.scalar(select(func.count()).select_from(TimbanganKiriman))==0
 payload={**raw,'kunci':f['kunci'],'waktu':f['values']['waktu'],'aksi':'selesai','pelanggan_id':'999'};h={'X-Timbangan-Kiriman':f['kunci'],'X-Timbangan-Akun':d['akun']}
 r=await klien.post(path,data=payload,headers=h);assert r.status_code==200 and r.json()['tersimpan'],r.text
 replay=await klien.post(path,data=payload,headers=h);assert replay.json()['tujuan']==r.json()['tujuan']
 async with database.SessionLocal()as db:
  t=await db.get(TimbanganTransaksi,tid);assert t.status_tiket=='SELESAI' and t.pelanggan_id==1 and t.supplier_id is None and not t.jasa
  assert float(t.berat_barang_kg)==9967.82 and float(t.tara_lain_kg)==7.5
  assert t.muatan[0].nomor_acuan=='ACUAN-HISTORIS' and float(t.muatan[0].berat_acuan_kg)==1234 and float(t.muatan[0].tara_per_karung_kg)==.1234
  assert await db.scalar(select(func.count()).select_from(TimbanganKiriman))==1
 detail=await klien.get(r.json()['tujuan']);assert detail.status_code==200 and 'Toko Uji' in detail.text

async def test_free_flags_status_customer_and_session_are_backend_owned(klien,monkeypatch):
 enable(monkeypatch);tid=await ticket(klien);api=f'/timbangan/api/v1/timbang-kedua/{tid}'
 monkeypatch.setenv('TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS','0');d=(await klien.get(api)).json();assert d['formulir']is None and 'mode=native' in d['redirect']
 enable(monkeypatch)
 async with database.SessionLocal()as db:
  db.add(Pelanggan(id=2,nama_pelanggan='Pemilik bebas B',kledo_contact_id=602));t=await db.get(TimbanganTransaksi,tid);t.pelanggan_id=2;await db.commit()
 d=(await klien.get(api+'?pelanggan_id=1')).json();assert d['formulir']['pihak']=='Pemilik bebas B' and 'pelanggan_id' not in d['formulir']['values']
 async with database.SessionLocal()as db:t=await db.get(TimbanganTransaksi,tid);t.status_transaksi='VOID';await db.commit()
 assert (await klien.get(api)).json()['formulir']is None
 async with database.SessionLocal()as db:a=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'));a.token_version+=1;await db.commit()
 assert (await klien.get(api)).status_code==401

@pytest.mark.parametrize('field,value',[('status_tiket','SELESAI'),('status_tiket','DITUTUP_PAKSA'),('status_transaksi','VOID'),('cara_timbang','PARTAI'),('cara_timbang','SEKALI'),('jasa',True),('supplier_id',1),('jenis_kode','CUSTOM'),('arah','KELUAR'),('arah','RETUR_MASUK'),('arah','RETUR_KELUAR'),('arah','TRANSFER'),('pengiriman_pk_id',3),('pengiriman_snapshot',{}),('lintasan_transfer',{})])
def test_free_scope_stays_narrow(monkeypatch,field,value):
 monkeypatch.setenv('TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS','1');d=dict(arah='BEBAS',jenis_kode='BEBAS',jasa=False,cara_timbang='DUA_KALI',status_tiket='TERBUKA',status_transaksi='AKTIF',pelanggan_id=2,supplier_id=None,pengiriman_pk_id=None,pengiriman_snapshot=None,lintasan_transfer=None)
 assert services.supported(N(**d));d[field]=value;assert not services.supported(N(**d))
