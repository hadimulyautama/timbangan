import unittest,os
from types import SimpleNamespace as N
from datetime import datetime
from unittest.mock import AsyncMock,MagicMock,patch
from fastapi import FastAPI
import httpx
from app.timbangan import logic,service
from app.timbangan.retur_masuk.persistence import dao,rust_reader
from app.timbangan.retur_masuk.presentation.serializers import project
from app.timbangan.retur_masuk.presentation import controllers

class OutReturnUI(unittest.IsolatedAsyncioTestCase):
 async def test_real_http_session_errors_are_json_without_changing_native(self):
  from app.timbangan.web import pasang
  from app.timbangan.db import get_db
  from app.timbangan.routes import _muat_setelan
  app=FastAPI();pasang(app)
  async def empty():yield None
  async def settings():return None
  app.dependency_overrides[get_db]=empty;app.dependency_overrides[_muat_setelan]=settings
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic')as c:
   for path in ['/timbangan/api/v1/retur-keluar/pilihan','/timbangan/api/v1/retur-keluar/formulir/RETUR_SUPPLIER']:
    res=await c.get(path);self.assertEqual(res.status_code,401);self.assertIn('application/json',res.headers['content-type'])
   self.assertIn((await c.get('/timbangan/timbang/RETUR_SUPPLIER')).status_code,(302,303,307))
 async def test_supplier_identity_zero_tare_and_signed_outgoing_preview(self):
  rule=logic.JENIS_PETA['RETUR_SUPPLIER'];master=N(aturan=lambda k:rule)
  local=dict(kode='RTS-UJI',kunci='synthetic-key',waktu=datetime(2026,12,13),kendaraan=[],sopir=[])
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=master)),patch.object(rust_reader,'baca',AsyncMock(return_value=local))as read,patch.object(service,'pihak_pilihan',AsyncMock(return_value=([N(id=7,nama_supplier='Nama sama')],[N(id=8,nama_supplier='Nama sama')])))as parties:
   raw,backend=await dao.formulir(N(),N(),'RETUR_SUPPLIER',direction=logic.RETUR_KELUAR)
  self.assertEqual(parties.await_args.args[1],logic.RETUR_KELUAR);self.assertEqual(read.await_args.kwargs,{'direction':logic.RETUR_KELUAR})
  f=project(dict(context={},raw=raw,kind=rule.kode,settings={}))['formulir']
  self.assertEqual((f['pihak_label'],f['pihak_field'],f['arah']),('Supplier','supplier_id','RETUR_KELUAR'));self.assertEqual([p['id']for p in f['pihak']],['7','8']);self.assertEqual(f['tara_isian'],'');self.assertEqual(f['kode_perkiraan'],'RTS-UJI');self.assertEqual(backend,'laravel-rust-local/native-policy')
 async def test_incoming_commodity_cannot_read_outgoing_parties(self):
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:logic.JENIS_PETA['RETUR_PELANGGAN']))),patch.object(rust_reader,'baca',AsyncMock(return_value=None)),patch.object(service,'pihak_pilihan',AsyncMock())as parties:
   with self.assertRaises(service.LayananError):await dao.formulir(N(),N(),'RETUR_PELANGGAN',direction=logic.RETUR_KELUAR)
   parties.assert_not_awaited()
 async def test_dynamic_outgoing_selection_excludes_other_directions(self):
  a=logic.JENIS_PETA['RETUR_SUPPLIER'];b=logic.JENIS_PETA['RETUR_PELANGGAN'];master=N(daftar=lambda **kw:[a,b],peta={a.kode:a,b.kode:b})
  with patch.object(dao.master_baca,'baca',AsyncMock(return_value=master)),patch.object(dao.setelan,'semua',AsyncMock(return_value={})):
   raw,_=await dao.formulir(N(),N(),None,direction=logic.RETUR_KELUAR)
  self.assertEqual([x['kode']for x in raw['choices']],['RETUR_SUPPLIER'])
 def test_outgoing_prefix_is_native_RTS_and_direction_is_closed(self):
  now=datetime(2026,12,13);actor=N(id=1,role='PETUGAS',token_version=1,perangkat_kode='UJI');p=rust_reader.parameters(actor,now,direction=logic.RETUR_KELUAR);self.assertEqual(p['kode_prefix'],'RTS-20261213-UJI-')
  raw=dict(contract=1,kendaraan_sejarah=[],kendaraan_master=[],sopir=[],aliases=[],nomor_terpakai=['RTS-20261213-UJI-009']);self.assertEqual(rust_reader.project(raw,p,now)['kode'],'RTS-20261213-UJI-002')
  with self.assertRaises(ValueError):rust_reader.parameters(actor,now,direction=logic.KELUAR)
 def test_feature_flags_are_independent_and_default_closed(self):
  dist=MagicMock();dist.__truediv__.return_value.is_file.return_value=True
  with patch.object(controllers,'DIST',dist),patch.dict(os.environ,{'TERAFLOW_REACT_RETUR_MASUK':'1','TERAFLOW_REACT_RETUR_KELUAR':'0'}):
   self.assertTrue(controllers.siap());self.assertFalse(controllers.siap(direction=logic.RETUR_KELUAR))
   os.environ['TERAFLOW_REACT_RETUR_MASUK']='0';os.environ['TERAFLOW_REACT_RETUR_KELUAR']='1'
   self.assertFalse(controllers.siap());self.assertTrue(controllers.siap(direction=logic.RETUR_KELUAR));self.assertFalse(controllers.siap(direction=logic.KELUAR))
 async def test_read_failure_message_keeps_outgoing_family_and_no_store(self):
  from sqlalchemy.exc import SQLAlchemyError
  import json
  with patch.object(controllers.use_cases,'baca',AsyncMock(side_effect=SQLAlchemyError('synthetic unavailable'))):
   res=await controllers.formulir(N(),N(),N(),'RETUR_SUPPLIER',direction=logic.RETUR_KELUAR)
  self.assertEqual(res.status_code,503);self.assertEqual(json.loads(res.body)['message'],'Formulir Retur Keluar belum dapat dibaca. Coba lagi.');self.assertIn('no-store',res.headers['cache-control'])
if __name__=='__main__':unittest.main()
