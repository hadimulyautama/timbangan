import unittest,json,copy,os
from types import SimpleNamespace as N
from unittest.mock import patch,AsyncMock
from app.timbangan.detail.persistence import dao,transfer_dao
from app.timbangan.detail.presentation import controllers

def raw():
 t={k:None for k in dao.SCALARS+dao.WEIGHTS}
 t.update(id=7,kode='TRF-SYN',tanggal='2026-12-14',arah='TRANSFER',jenis_kode='TRANSFER',cara_timbang='DUA_KALI',jasa=False,terkunci=False,jumlah_karung=100,jumlah_revisi=0,status_tiket='SELESAI',status_transaksi='AKTIF',timbang1_kg='10500.000',timbang2_kg='6500.000',total_tara_kg='10.580',tara_lain_kg='2.000',berat_barang_kg='3989.420',pihak='Legacy',muatan=[],langkah=[],cetak=[],pemeriksaan=None)
 t['transfer']={'lintasan_data':{'versi':1,'asal':{'nama':'G1 tersimpan'},'tujuan':{'nama':'Silo tersimpan'}},'pihak_nama':'Legacy','perangkat_kode':'SYN','petugas1':'Petugas sintetis','petugas2':None,'petugas_cetak':[]}
 return {'state':'detail','ticket':t}
class TransferDetail(unittest.IsolatedAsyncioTestCase):
 def test_home_return_is_explicitly_scoped_to_transfer_and_external_return_stays_denied(self):
  from app.timbangan.detail.business.services import kembali
  self.assertEqual(kembali('/timbangan/',allow_home=True),'/timbangan/')
  self.assertEqual(kembali('/timbangan/'),'/timbangan/transaksi')
  for path in ['https://evil.invalid/timbangan/','//evil.invalid/timbangan/','/timbangan/?new=1','/timbangan/\\evil']:
   self.assertEqual(kembali(path,allow_home=True),'/timbangan/transaksi')

 def test_exact_stored_projection_and_legacy_text_without_master_lookup(self):
  source=raw();before=copy.deepcopy(source);t=transfer_dao.decode(source,7)['ticket'];self.assertEqual(source,before)
  self.assertEqual(t['transfer']['kemasan'],'8.580');self.assertEqual(t['transfer']['lintasan'],'G1 tersimpan → Silo tersimpan');self.assertEqual(t['berat_barang_kg'],'3989.420')
  source['ticket']['transfer']['lintasan_data']=None;t=transfer_dao.decode(source,7)['ticket'];self.assertEqual(t['transfer']['lintasan'],'Legacy');self.assertFalse(t['transfer']['terstruktur'])
 def test_reject_changed_contract_and_preserve_old_codec_scope(self):
  for change in ['direction','mode','id','nonfinite','extra','snapshot','print']:
   d=raw();t=d['ticket']
   if change=='direction':t['arah']='MASUK'
   if change=='mode':t['cara_timbang']='PARTAI'
   if change=='id':t['id']=8
   if change=='nonfinite':t['timbang1_kg']='NaN'
   if change=='extra':t['price']='secret'
   if change=='snapshot':t['transfer']['lintasan_data']['_pengiriman_pk']={}
   if change=='print':t['transfer']['petugas_cetak']=[{'urutan':1,'nama':'x'}]
   with self.assertRaises((ValueError,TypeError)):transfer_dao.decode(d,7)
  common=raw()['ticket'];common.pop('transfer')
  with self.assertRaises(ValueError):dao.codec({'state':'detail','ticket':common},7,3)
 def test_open_and_void_never_invent_final_or_recalculate_stored_weights(self):
  d=raw();d['ticket'].update(status_tiket='TERBUKA',timbang2_kg='6500.000',total_tara_kg=None,berat_barang_kg=None)
  d['ticket']['muatan']=[dict(urutan=1,jenis_kode='TRANSFER',jumlah_karung=2,tara_per_karung_kg='0.0858',berat_acuan_kg='0.000',nomor_acuan=None,catatan=None)]
  p=transfer_dao.decode(d,7)['ticket']['transfer'];self.assertIsNone(p['kemasan']);self.assertEqual(p['karung'],2)
  d['ticket'].update(status_tiket='SELESAI',status_transaksi='VOID',total_tara_kg='10.580',berat_barang_kg='3989.420');self.assertEqual(transfer_dao.decode(d,7)['ticket']['berat_barang_kg'],'3989.420')
 async def test_default_off_and_unavailable_keep_complete_native_page(self):
  with patch.dict(os.environ,{'TERAFLOW_REACT_DETAIL_TRANSFER':'0'}):self.assertEqual((await transfer_dao.baca(7,N()))[0],{'state':'native','ticket':None})
  with patch.dict(os.environ,{'TERAFLOW_REACT_DETAIL_TRANSFER':'1','TERAFLOW_RUST_DETAIL_TRANSFER':'1'}),patch.object(transfer_dao,'sumber_cocok',return_value=False):self.assertEqual((await transfer_dao.baca(7,N()))[1],'native')
 async def test_actual_http_json_auth_and_native_html_stay_separate(self):
  from fastapi import FastAPI
  import httpx
  from app.timbangan.web import pasang
  from app.timbangan.db import get_db
  from app.timbangan.routes import _muat_setelan
  app=FastAPI();pasang(app)
  async def empty():yield None
  async def settings():return None
  app.dependency_overrides[get_db]=empty;app.dependency_overrides[_muat_setelan]=settings
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic')as c:
   r=await c.get('/timbangan/api/v1/detail-transfer?id=7');self.assertEqual(r.status_code,401);self.assertIn('application/json',r.headers['content-type']);self.assertEqual(r.headers['cache-control'],'no-store')
   self.assertEqual((await c.get('/timbangan/transaksi/7')).status_code,303)
 async def test_scope_and_id_rejected_before_new_reader(self):
  from starlette.requests import Request
  a=N(id=1,role='PETUGAS')
  request=Request({'type':'http','path':'/timbangan/api/v1/detail-transfer','query_string':b'','headers':[(b'x-teraflow-scope',b'stale')],'scheme':'http','server':('test',80)})
  with patch('app.timbangan.detail.persistence.repositories.Transfer.baca',AsyncMock())as read:
   self.assertEqual((await controllers.baca_transfer(request,a,'0')).status_code,422)
   self.assertEqual((await controllers.baca_transfer(request,a,'7')).status_code,409);read.assert_not_awaited()
if __name__=='__main__':unittest.main()
