import json,os,unittest
from types import SimpleNamespace as N
from datetime import datetime
from unittest.mock import AsyncMock,MagicMock,patch
from app.timbangan import logic,service,lintasan_transfer
from app.timbangan.transfer_ui.persistence import dao,rust_reader
from app.timbangan.transfer_ui.presentation import controllers,serializers
class TransferUI(unittest.IsolatedAsyncioTestCase):
 async def test_real_http_new_paths_require_json_session_keep_html_redirect(self):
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
   for p in ['/timbangan/api/v1/transfer-ui/pilihan','/timbangan/api/v1/transfer-ui/formulir/TRANSFER']:
    r=await c.get(p);self.assertEqual(r.status_code,401);self.assertIn('application/json',r.headers['content-type'])
   r=await c.post('/timbangan/api/v1/transfer-ui/periksa-isian',json={});self.assertEqual(r.status_code,401);self.assertIn('application/json',r.headers['content-type'])
   self.assertIn((await c.get('/timbangan/timbang/TRANSFER')).status_code,(302,303,307))
 async def test_native_location_policy_no_contact_or_integration_projection(self):
  rule=logic.JENIS_PETA['TRANSFER'];master=N(aturan=lambda k:rule,tara={'TRANSFER':0.25})
  locations={'asal':[{'nilai':'1','nama':'G1 sintetis'}],'tujuan':[{'nilai':'silo:4','nama':'Silo C1'}]}
  local=dict(kode='TRF-PERKIRAAN',kunci='synthetic-key',waktu=datetime(2026,12,14),kendaraan=[],sopir=[])
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=master)),patch.object(rust_reader,'baca',AsyncMock(return_value=local)),patch.object(lintasan_transfer,'pilihan',AsyncMock(return_value=locations)),patch.object(service,'pihak_pilihan',AsyncMock())as contacts:
   raw,reader=await dao.formulir(N(),N(),'TRANSFER')
  f=serializers.project(dict(context={},raw=raw,kind='TRANSFER',settings={}))['formulir']
  contacts.assert_not_awaited();self.assertEqual(f['transfer'],{**locations,'nopol_wajib':False,'tidak_lengkap':False});self.assertEqual(f['pihak'],[]);self.assertEqual(f['tara_isian'],'0.2500');self.assertEqual(reader,'laravel-rust-local/native-policy')
  self.assertNotIn('pengiriman_pk_id',f);self.assertNotIn('harga',json.dumps(f));self.assertNotIn('hpp',json.dumps(f))
 async def test_other_direction_rejected_before_locations(self):
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:logic.JENIS_PETA['BEBAS']))),patch.object(rust_reader,'baca',AsyncMock(return_value=None)),patch.object(lintasan_transfer,'pilihan',AsyncMock())as locations:
   with self.assertRaises(service.LayananError):await dao.formulir(N(),N(),'BEBAS')
   locations.assert_not_awaited()
 async def test_raw_advice_uses_native_parsers_and_location_guard(self):
  from app.timbangan.transfer_ui.business.services import periksa
  raw={'berat_kg':'13.600','tara_per_karung_kg':'0.250','transfer_asal':'1','transfer_tujuan':'silo:99'};copy=dict(raw)
  with patch.object(lintasan_transfer,'baca',AsyncMock(side_effect=lintasan_transfer.LintasanTidakSah('Tujuan tidak sah.')))as guard:r=await periksa(raw,db=N())
  guard.assert_awaited_once();self.assertEqual(r['errors'],{'transfer_tujuan':'Tujuan tidak sah.'});self.assertEqual(raw,copy)
 async def test_advice_scope_denied_before_location_and_rule_reads(self):
  from app.timbangan.transfer_ui.business import use_cases
  from app.timbangan.antrean.business.services import SesiBerubah
  actor=N(id=1,username='synthetic',nama='Synthetic',role='PETUGAS',role_label='Petugas Timbang',is_admin=False,token_version=1,status='aktif',perangkat_kode='UJI')
  with patch.object(service,'aturan_untuk',AsyncMock())as read:
   with self.assertRaises(SesiBerubah):await use_cases.periksa_isian(N(headers={'x-teraflow-scope':'foreign'},cookies={}),actor,{'jenis_kode':'TRANSFER'},N())
   read.assert_not_awaited()
 def test_feature_default_off_independent_of_partai(self):
  dist=MagicMock();dist.__truediv__.return_value.is_file.return_value=True
  with patch.object(controllers,'DIST',dist),patch.dict(os.environ,{'TERAFLOW_REACT_TRANSFER_UI':'0','TERAFLOW_REACT_PARTAI_FORM':'1'}):
   self.assertFalse(controllers.siap());os.environ['TERAFLOW_REACT_TRANSFER_UI']='1';self.assertTrue(controllers.siap())
 def test_trf_prefix_not_number_reservation(self):
  p=rust_reader.parameters(N(id=1,role='PETUGAS',token_version=1,perangkat_kode='UJI'),datetime(2026,12,14));self.assertEqual(p['kode_prefix'],'TRF-20261214-UJI-')
  d=dict(contract=1,kendaraan_sejarah=[],kendaraan_master=[],sopir=[],aliases=[],nomor_terpakai=['TRF-20261214-UJI-009']);self.assertEqual(rust_reader.project(d,p,datetime(2026,12,14))['kode'],'TRF-20261214-UJI-002')
if __name__=='__main__':unittest.main()
