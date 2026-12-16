"""Synthetic Jasa slice: real HTTP/session/Native writer; no production data."""
import copy,json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace as N
import pytest
from sqlalchemy import select,func
from test_web import app_uji,klien,login
from app import database
from app.models import Pelanggan
from app.timbangan import service
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganKiriman
from app.timbangan.timbang_kedua.business import services,native_context
from app.timbangan.timbang_kedua.persistence.dao import decode,FIELDS,MUATAN
from starlette.requests import Request

async def ticket(client):
 await login(client)
 r=await client.post('/timbangan/jasa/GABAH_BASAH',data=dict(kunci='jasa-second-first',pelanggan_id='1',berat_kg='15.000',nomor_polisi='W 123 UJ',nama_sopir='Sopir Sintetis',jumlah_karung='200',tara_per_karung_kg='0',berat_acuan_kg='9900',nomor_acuan='TITIPAN-UJI'))
 assert r.status_code==200,r.text
 async with database.SessionLocal()as db:
  t=await db.scalar(select(TimbanganTransaksi).where(TimbanganTransaksi.nomor_polisi=='W 123 UJ'));assert t and t.jasa and t.pelanggan_id==1 and t.supplier_id is None
  t.timbang1_waktu-=timedelta(minutes=5);await db.commit();return t.id

def enable(monkeypatch):
 for key in ('TERAFLOW_REACT_TIMBANG_KEDUA','TERAFLOW_REACT_TIMBANG_KEDUA_JASA','TERAFLOW_REACT_OPERATOR'):monkeypatch.setenv(key,'1')

async def test_jasa_active_ticket_preview_native_finish_replay_and_detail(klien,monkeypatch):
 enable(monkeypatch);tid=await ticket(klien);path=f'/timbangan/tiket/{tid}'
 active=await klien.get('/timbangan/tiket?tab=truk&kegiatan=JASA');assert active.status_code==200 and active.headers['x-teraflow-frontend']=='react-operator-v1'
 native=await klien.get('/timbangan/tiket?tab=truk&kegiatan=JASA&mode=native');assert path in native.text
 r=await klien.get(f'/timbangan/api/v1/timbang-kedua/{tid}');assert r.status_code==200,r.text;d=r.json();f=d['formulir'];assert f['jasa']is True and f['pihak']=='Toko Uji'
 assert (await klien.get(path)).headers['x-teraflow-frontend']=='react-timbang-kedua-v1'
 assert 'JASA — titipan pelanggan' in (await klien.get(path+'?mode=native')).text
 raw=dict(berat_kg='5.000',jumlah_karung='200',tara_per_karung_kg='0.250',berat_acuan_kg='9900',nomor_acuan='TITIPAN-UJI')
 preview=await klien.post(path+'/pratinjau',data=raw,headers={'x-teraflow-scope':d['scope']});assert preview.status_code==200 and preview.json()['nilai']['Berat barang']=='9.950 kg'
 async with database.SessionLocal()as db:
  t=await db.get(TimbanganTransaksi,tid);assert t.timbang2_kg is None and await db.scalar(select(func.count()).select_from(TimbanganKiriman))==0
 payload={**raw,'kunci':f['kunci'],'waktu':f['values']['waktu'],'aksi':'selesai','pelanggan_id':'9999'};headers={'X-Timbangan-Kiriman':f['kunci'],'X-Timbangan-Akun':d['akun']}
 first=await klien.post(path,data=payload,headers=headers);assert first.status_code==200 and first.json()['tersimpan'],first.text
 replay=await klien.post(path,data=payload,headers=headers);assert replay.json()['tujuan']==first.json()['tujuan']
 async with database.SessionLocal()as db:
  t=await db.get(TimbanganTransaksi,tid);assert t.status_tiket=='SELESAI' and t.jasa and t.pelanggan_id==1 and t.supplier_id is None and t.berat_barang_kg==9950
  assert await db.scalar(select(func.count()).select_from(TimbanganKiriman))==1
 detail=await klien.get(first.json()['tujuan']);assert detail.status_code==200 and 'Toko Uji' in detail.text

async def test_jasa_customer_change_is_read_from_ticket_and_request_cannot_reassign(klien,monkeypatch):
 enable(monkeypatch);tid=await ticket(klien)
 async with database.SessionLocal()as db:
  db.add(Pelanggan(id=2,nama_pelanggan='Pemilik B sintetis',kledo_contact_id=602));await db.flush();t=await db.get(TimbanganTransaksi,tid);t.pelanggan_id=2;await db.commit()
 r=await klien.get(f'/timbangan/api/v1/timbang-kedua/{tid}?pelanggan_id=1');assert r.status_code==200;f=r.json()['formulir'];assert f['pihak']=='Pemilik B sintetis' and f['jasa']is True
 assert 'pelanggan_id' not in f['values'] and 'Toko Uji' not in json.dumps(f)

@pytest.mark.parametrize('field,value',[('status_tiket','SELESAI'),('status_tiket','DITUTUP_PAKSA'),('status_transaksi','VOID'),('cara_timbang','PARTAI'),('pelanggan_id',None),('supplier_id',1),('arah','KELUAR'),('arah','RETUR_MASUK'),('arah','RETUR_KELUAR'),('arah','TRANSFER'),('pengiriman_pk_id',3),('pengiriman_snapshot',{}),('lintasan_transfer',{})])
def test_jasa_scope_remains_narrow(monkeypatch,field,value):
 monkeypatch.setenv('TERAFLOW_REACT_TIMBANG_KEDUA_JASA','1')
 d=dict(arah='MASUK',jasa=True,cara_timbang='DUA_KALI',status_tiket='TERBUKA',status_transaksi='AKTIF',pelanggan_id=2,supplier_id=None,pengiriman_pk_id=None,pengiriman_snapshot=None,lintasan_transfer=None)
 assert services.supported(N(**d));d[field]=value;assert not services.supported(N(**d))

async def test_jasa_flag_off_and_changed_status_use_native_and_session_is_backend_owned(klien,monkeypatch):
 enable(monkeypatch);tid=await ticket(klien);api=f'/timbangan/api/v1/timbang-kedua/{tid}'
 monkeypatch.delenv('TERAFLOW_REACT_TIMBANG_KEDUA_JASA',raising=False)
 d=(await klien.get(api)).json();assert d['formulir']is None and 'mode=native' in d['redirect']
 enable(monkeypatch)
 async with database.SessionLocal()as db:t=await db.get(TimbanganTransaksi,tid);t.status_transaksi='VOID';await db.commit()
 d=(await klien.get(api)).json();assert d['formulir']is None
 async with database.SessionLocal()as db:a=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'));a.token_version+=1;await db.commit()
 r=await klien.get(api);assert r.status_code==401 and r.json()['code']=='SESSION_EXPIRED'
