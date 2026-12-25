"""Contrat perjalanan PK: form nyata, replay, kegagalan RPC dan hak koreksi."""
from uuid import uuid4
import pytest
from sqlalchemy import select,func,text
from test_web import app_uji,klien,login,kode_dari
from test_rincian_transfer import master
from app import database
from app.timbangan import transfer_pk as p,service,klien_produksi as rpc
from app.timbangan.models import TimbanganTransaksi,TimbanganAkun

@pytest.fixture
async def plan(klien,monkeypatch):
 await master()
 data=dict(id=51,status='dalam_perjalanan',sidik='f'*64,nomor_polisi='K 9773 J',nama_sopir='Sopir Uji',total='2000',items=[dict(id=1,permintaan_id=1,lot='LOT-01',berat_kg='2000')],lintasan=dict(versi=1,asal=dict(gudang_id=101,nama='Gudang asal'),tujuan=dict(gudang_id=102,silo_id=None,pilihan='gudang:102',nama='Tumpukan tujuan')))
 async def pilihan(*a,**kw):return data.copy()
 monkeypatch.setattr(p,'pilihan',pilihan)
 async with database.SessionLocal() as db:
  # Tabel ini dimiliki PadiFlow; TeraFlow hanya membaca statusnya.
  await db.execute(text('CREATE TABLE pengiriman_pk(id INTEGER PRIMARY KEY,status TEXT)'))
  await db.execute(text("INSERT INTO pengiriman_pk VALUES(51,'dalam_perjalanan')"));await db.commit()
 await login(klien)
 return data

async def first(klien):
 page=await klien.get('/timbangan/timbang/TRANSFER?pengiriman_pk_id=51')
 assert page.status_code==200 and 'LOT-01' in page.text and 'value="K 9773 J"' in page.text
 body=dict(kunci=kode_dari(page.text),berat_kg='8500',nama_sopir='Sopir Uji',nomor_polisi='K 9773 J',pengiriman_pk_id='51',jumlah_karung='40',tara_per_karung_kg='0',lintasan_format='1',transfer_asal='101',transfer_tujuan='gudang:102')
 response=await klien.post('/timbangan/timbang/TRANSFER',data=body)
 assert 'Timbang pertama tersimpan' in response.text,response.text[-3000:]
 async with database.SessionLocal() as db:tid=await db.scalar(select(TimbanganTransaksi.id))
 return tid,body

@pytest.mark.fondasi_multi
async def test_form_replay_dan_selesai_tanpa_menggandakan(klien,plan,monkeypatch):
 tid,body=await first(klien)
 await klien.post('/timbangan/timbang/TRANSFER',data=body)
 async with database.SessionLocal() as db:
  assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==1
  t=await db.get(TimbanganTransaksi,tid);assert t.pengiriman_pk_id==51 and t.lintasan_transfer['_pengiriman_pk']['total']=='2000'
 calls=[]
 monkeypatch.setattr(rpc,'terkonfigurasi',lambda:True)
 async def minta(method,path,**kw):
  calls.append(path)
  # A fresh connection proves the caller released its write transaction.
  async with database.SessionLocal() as db:assert (await db.get(TimbanganTransaksi,tid)).status_tiket=='SELESAI'
  return dict(ok=True,status='selesai')
 monkeypatch.setattr(rpc,'_minta',minta)
 r=await klien.post(f'/timbangan/tiket/{tid}',data={'berat_kg':'6500'})
 assert r.status_code==200 and 'stok telah tercatat' in r.text,str(r.url)
 assert len(calls)==1
 async with database.SessionLocal() as db:
  t=await db.get(TimbanganTransaksi,tid);assert t.berat_barang_kg==2000 and t.pengiriman_pk_status=='selesai'
  # Actual PadiFlow status, not the cache, protects a stock-affecting correction.
  await db.execute(text("UPDATE pengiriman_pk SET status='selesai' WHERE id=51"));await db.commit()
  a=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='wahid'))
  with pytest.raises(service.LayananError,match='Stok perjalanan'):await p.penjaga_koreksi(db,t,{'timbang2_kg':6400},None)

@pytest.mark.fondasi_multi
async def test_rpc_terputus_dan_ulang_termasuk_keputusan_admin(klien,plan,monkeypatch):
 tid,_=await first(klien);monkeypatch.setattr(rpc,'terkonfigurasi',lambda:True)
 async def putus(*a,**kw):raise rpc.ProduksiTakTersedia('Jaringan putus')
 monkeypatch.setattr(rpc,'_minta',putus)
 r=await klien.post(f'/timbangan/tiket/{tid}',data={'berat_kg':'6510'})
 assert r.status_code==200 and 'Menunggu penyelesaian otomatis' in r.text
 async def wait(*a,**kw):return dict(ok=True,status='menunggu_admin')
 monkeypatch.setattr(rpc,'_minta',wait);p._terakhir=0;await p.sinkron_tertunda()
 async with database.SessionLocal() as db:assert (await db.get(TimbanganTransaksi,tid)).pengiriman_pk_status=='menunggu_admin'
 async def accepted(*a,**kw):return dict(ok=True,status='selesai')
 monkeypatch.setattr(rpc,'_minta',accepted);p._terakhir=0;await p.sinkron_tertunda()
 async with database.SessionLocal() as db:assert (await db.get(TimbanganTransaksi,tid)).pengiriman_pk_status=='selesai'

async def test_satu_perjalanan_satu_tiket_dan_identitas_tidak_boleh_dibuang(klien,plan):
 tid,body=await first(klien)
 r=await klien.post('/timbangan/timbang/TRANSFER',data={**body,'kunci':str(uuid4())})
 assert 'sudah memiliki tiket' in r.text
 r=await klien.post('/timbangan/timbang/TRANSFER',data={**body,'pengiriman_pk_id':''})
 assert 'transfer berbeda' in r.text
 async with database.SessionLocal() as db:
  t=await db.get(TimbanganTransaksi,tid)
  from app.timbangan.tautan_produksi import pastikan_bebas_tautan
  with pytest.raises(service.LayananError):await pastikan_bebas_tautan(db,t,tindakan="Membatalkan")


@pytest.fixture
def sakelar(monkeypatch):
 """Sakelar integrasi yang bisa dibalik; pembaca aslinya diuji di mode mandiri Pengiriman."""
 from app.timbangan import mode_mandiri
 keadaan=dict(mandiri=False)
 async def aktif(db):return keadaan['mandiri']
 monkeypatch.setattr(mode_mandiri,'aktif',aktif)
 return keadaan

async def koreksi(tid,kg):
 async with database.SessionLocal() as db:
  t=await db.get(TimbanganTransaksi,tid)
  a=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='wahid'))
  await service.koreksi_transaksi(db,trx=t,akun=a,perubahan={'timbang2_kg':kg},alasan='Salah baca jembatan',versi=service.versi_tiket(t))
  await db.commit()

async def status_tiket(tid):
 async with database.SessionLocal() as db:
  t=await db.get(TimbanganTransaksi,tid);return t.pengiriman_pk_status,t.berat_barang_kg

async def test_integrasi_mati_selesai_tanpa_padiflow_lalu_dilanjutkan(klien,plan,monkeypatch,sakelar):
 tid,_=await first(klien);sakelar['mandiri']=True
 calls=[];jawaban=dict(ok=True,status='selesai')
 async def minta(method,path,**kw):calls.append(path);return jawaban
 monkeypatch.setattr(rpc,'terkonfigurasi',lambda:True);monkeypatch.setattr(rpc,'_minta',minta)
 assert 'belum mencatat stok perjalanan' in (await klien.get(f'/timbangan/tiket/{tid}')).text
 r=await klien.post(f'/timbangan/tiket/{tid}',data={'berat_kg':'6500'})
 assert r.status_code==200 and 'integrasi tidak aktif' in r.text and 'Menunggu penyelesaian otomatis' not in r.text
 p._terakhir=0;await p.sinkron_tertunda()
 assert not calls and await status_tiket(tid)==('baru',2000)
 # Masih menunggu di PadiFlow: berat tetap boleh dikoreksi tanpa jaringan.
 await koreksi(tid,6490);assert not calls and await status_tiket(tid)==('baru',2010)
 # Integrasi nyala lagi: hasil terakhir dilanjutkan tepat sekali.
 sakelar['mandiri']=False
 for _ in range(2):p._terakhir=0;await p.sinkron_tertunda()
 assert len(calls)==1 and await status_tiket(tid)==('selesai',2010)

@pytest.mark.parametrize('lewat',['poller','koreksi'])
async def test_perjalanan_batal_berhenti_dikirim_dan_boleh_dikoreksi(klien,plan,monkeypatch,sakelar,lewat):
 tid,_=await first(klien);sakelar['mandiri']=True
 calls=[]
 async def minta(method,path,**kw):calls.append(path);return dict(ok=True,status='dibatalkan')
 monkeypatch.setattr(rpc,'terkonfigurasi',lambda:True);monkeypatch.setattr(rpc,'_minta',minta)
 await klien.post(f'/timbangan/tiket/{tid}',data={'berat_kg':'6500'})
 async with database.SessionLocal() as db:
  await db.execute(text("UPDATE pengiriman_pk SET status='dibatalkan' WHERE id=51"));await db.commit()
 if lewat=='koreksi':await koreksi(tid,6490)
 sakelar['mandiri']=False
 for _ in range(3):p._terakhir=0;await p.sinkron_tertunda()
 assert len(calls)==(1 if lewat=='poller' else 0) and (await status_tiket(tid))[0]=='dibatalkan'
 # Sesudah tabel PadiFlow terpisah pun, status akhir ini cukup untuk koreksi.
 async with database.SessionLocal() as db:await db.execute(text('DROP TABLE pengiriman_pk'));await db.commit()
 await koreksi(tid,6480);assert await status_tiket(tid)==('dibatalkan',2020)
 page=await klien.get(f'/timbangan/transaksi/{tid}?mode=native')
 assert 'Perjalanan dibatalkan di PadiFlow' in page.text and 'diulang otomatis' not in page.text

async def test_muatan_perjalanan_ditolak_jelas_saat_integrasi_mati(klien,monkeypatch,sakelar):
 await login(klien);sakelar['mandiri']=True
 async def terlarang(*a,**kw):raise AssertionError('Tidak boleh memanggil PadiFlow')
 monkeypatch.setattr(rpc,'_minta',terlarang)
 async with database.SessionLocal() as db:a=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='wahid'))
 a.akun_id=1
 with pytest.raises(service.LayananError,match='Transfer Internal biasa'):await p.pilihan(51,a)
