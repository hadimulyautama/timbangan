import json,os,unittest
from types import SimpleNamespace as N
from datetime import datetime
from unittest.mock import AsyncMock,MagicMock,patch
from app.timbangan import logic,service
from app.timbangan.jasa_timbang.persistence import dao,rust_reader
from app.timbangan.jasa_timbang.presentation import controllers,serializers
from app.timbangan.jasa_timbang.business.services import periksa as check
def periksa(raw):return check(raw,aturan=logic.JENIS_PETA['BEBAS'])
class FreeWeighUI(unittest.IsolatedAsyncioTestCase):
 async def test_real_http_new_paths_require_json_session_and_keep_html_redirect(self):
  from fastapi import FastAPI
  import httpx
  from app.timbangan.web import pasang
  from app.timbangan.db import get_db
  from app.timbangan.routes import _muat_setelan
  app=FastAPI();pasang(app)
  async def empty():yield None
  async def settings():return None
  app.dependency_overrides[get_db]=empty;app.dependency_overrides[_muat_setelan]=settings
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic') as c:
   for path in ['/timbangan/api/v1/jasa-timbang/pilihan','/timbangan/api/v1/jasa-timbang/formulir/BEBAS']:
    res=await c.get(path);self.assertEqual(res.status_code,401);self.assertIn('application/json',res.headers['content-type'])
   res=await c.post('/timbangan/api/v1/jasa-timbang/periksa-isian',json={});self.assertEqual(res.status_code,401);self.assertIn('application/json',res.headers['content-type'])
   self.assertIn((await c.get('/timbangan/timbang/BEBAS')).status_code,(302,303,307))
 async def test_native_customer_choices_and_server_owned_one_two_mode_metadata(self):
  rule=logic.JENIS_PETA['BEBAS'];now=datetime(2026,12,14)
  local=dict(kode='BBS-PERKIRAAN',kunci='synthetic-key',waktu=now,kendaraan=[],sopir=[])
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:rule))),patch.object(rust_reader,'baca',AsyncMock(return_value=local)),patch.object(service,'pihak_pilihan',AsyncMock(return_value=([N(id=7,nama_pelanggan='Nama sama')],[N(id=8,nama_pelanggan='Nama sama')]))) as parties:
   raw,reader=await dao.formulir(N(),N(),'BEBAS')
  f=serializers.project(dict(context={},raw=raw,kind='BEBAS',settings={}))['formulir']
  self.assertEqual(parties.await_args.args[1],logic.BEBAS);self.assertEqual((f['arah'],f['pihak_label'],f['pihak_field']),('BEBAS','Pemilik barang','supplier_id'))
  self.assertEqual([p['id'] for p in f['pihak']],['7','8']);self.assertFalse(f['bebas']['nopol_wajib']);self.assertEqual(f['bebas']['cara_awal'],'DUA_KALI')
  self.assertEqual([(x['nilai'],x['jumlah_karung_wajib']) for x in f['bebas']['cara_pilihan']],[('DUA_KALI',False),('SEKALI',True)]);self.assertEqual(reader,'laravel-rust-local/native-policy')
 async def test_other_direction_cannot_read_free_weigh_contacts(self):
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:logic.JENIS_PETA['RETUR_SUPPLIER']))),patch.object(rust_reader,'baca',AsyncMock(return_value=None)),patch.object(service,'pihak_pilihan',AsyncMock()) as parties:
   with self.assertRaises(service.LayananError):await dao.formulir(N(),N(),'RETUR_SUPPLIER')
   parties.assert_not_awaited()
 async def test_selection_contains_only_current_free_weigh_direction(self):
  a=logic.JENIS_PETA['BEBAS'];b=logic.JENIS_PETA['RETUR_PELANGGAN'];master=N(daftar=lambda **kw:[a,b],peta={a.kode:a,b.kode:b})
  with patch.object(dao.master_baca,'baca',AsyncMock(return_value=master)),patch.object(dao.setelan,'semua',AsyncMock(return_value={})):
   raw,_=await dao.formulir(N(),N(),None)
  self.assertEqual([x['kode']for x in raw['choices']],['BEBAS'])
 def test_BBS_read_preview_uses_native_prefix_not_incoming_or_returns(self):
  actor=N(id=1,role='PETUGAS',token_version=1,perangkat_kode='UJI');now=datetime(2026,12,14);p=rust_reader.parameters(actor,now)
  self.assertEqual(p['kode_prefix'],'BBS-20261214-UJI-')
  raw=dict(contract=1,kendaraan_sejarah=[],kendaraan_master=[],sopir=[],aliases=[],nomor_terpakai=['BBS-20261214-UJI-009'])
  self.assertEqual(rust_reader.project(raw,p,now)['kode'],'BBS-20261214-UJI-002')
 def test_new_tare_and_mode_advice_delegates_without_mutating_raw_values(self):
  raw={'berat_kg':'13.600','tara_lain_kg':'0.250','jumlah_karung':'1','cara_timbang':'SEKALI','nomor_polisi':''};before=dict(raw);r=periksa(raw)
  self.assertEqual(raw,before);self.assertEqual(r['errors'],{})
  self.assertIn('tara_lain_kg',periksa({**raw,'tara_lain_kg':'not-a-weight'})['errors'])
  self.assertIn('cara_timbang',periksa({**raw,'cara_timbang':'PARTAI'})['errors'])
  self.assertIn('jumlah_karung',periksa({**raw,'jumlah_karung':''})['errors'])
 def test_new_feature_is_default_off_and_independent_of_return_flags(self):
  dist=MagicMock();dist.__truediv__.return_value.is_file.return_value=True
  with patch.object(controllers,'DIST',dist),patch.dict(os.environ,{'TERAFLOW_REACT_JASA_TIMBANG':'0','TERAFLOW_REACT_RETUR_KELUAR':'1'}):
   self.assertFalse(controllers.siap());os.environ['TERAFLOW_REACT_JASA_TIMBANG']='1';self.assertTrue(controllers.siap())
 async def test_read_failure_has_own_family_and_no_store(self):
  from sqlalchemy.exc import SQLAlchemyError
  with patch.object(controllers.use_cases,'baca',AsyncMock(side_effect=SQLAlchemyError('synthetic'))):
   r=await controllers.formulir(N(),N(),N(),'BEBAS')
  self.assertEqual(r.status_code,503);self.assertIn('Jasa Timbang',json.loads(r.body)['message']);self.assertIn('no-store',r.headers['cache-control'])
class FreeWeighPolicyDelta(unittest.IsolatedAsyncioTestCase):
 def test_current_commodity_rule_controls_once_requirement_on_server(self):
  from dataclasses import replace
  rule=replace(logic.JENIS_PETA['BEBAS'],kode='HS_SYNTH',sumber_tara=logic.TARA_MANUAL,ambang_jenis=logic.AMBANG_TIDAK_ADA)
  self.assertTrue(service.samping_curah(rule));self.assertEqual(check({'cara_timbang':'SEKALI','jumlah_karung':''},aturan=rule)['errors'],{})
 async def test_new_advice_scope_is_checked_before_rule_read(self):
  from app.timbangan.jasa_timbang.business import use_cases
  from app.timbangan.antrean.business.services import SesiBerubah
  actor=N(id=1,username='synthetic',nama='Synthetic',role='PETUGAS',role_label='Petugas Timbang',is_admin=False,token_version=1,status='aktif',perangkat_kode='UJI')
  with patch.object(service,'aturan_untuk',AsyncMock())as read:
   with self.assertRaises(SesiBerubah):await use_cases.periksa_isian(N(headers={'x-teraflow-scope':'foreign'},cookies={}),actor,{'jenis_kode':'BEBAS'},N())
   read.assert_not_awaited()
if __name__=='__main__':unittest.main()
