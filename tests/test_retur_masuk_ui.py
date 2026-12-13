import asyncio,unittest
from types import SimpleNamespace as N
from datetime import datetime
from decimal import Decimal
from unittest.mock import AsyncMock,patch
from fastapi import FastAPI
import httpx
from app.timbangan import logic,service
from app.timbangan.retur_masuk.persistence import dao,rust_reader
from app.timbangan.retur_masuk.presentation.serializers import project

class ReturnUI(unittest.IsolatedAsyncioTestCase):
 async def test_real_unauthenticated_http_is_json_and_native_still_redirects(self):
  from app.timbangan.web import pasang
  app=FastAPI();pasang(app)
  from app.timbangan.db import get_db
  async def empty_db():yield None
  app.dependency_overrides[get_db]=empty_db
  from app.timbangan.routes import _muat_setelan
  async def empty_settings():return None
  app.dependency_overrides[_muat_setelan]=empty_settings
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic')as c:
   r=await c.get('/timbangan/api/v1/retur-masuk/formulir/RETUR_PELANGGAN');self.assertEqual(r.status_code,401);self.assertIn('application/json',r.headers['content-type'])
   r=await c.get('/timbangan/timbang/RETUR_PELANGGAN');self.assertIn(r.status_code,(302,303,307))
 async def test_customer_mapping_zero_tare_and_native_number_preview(self):
  rule=logic.JENIS_PETA['RETUR_PELANGGAN'];master=N(aturan=lambda k:rule,tara={rule.kode:Decimal('.25')})
  local=dict(kode='RTP-UJI',kunci='synthetic-key',waktu=datetime(2026,12,13),kendaraan=[],sopir=[])
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={'kapasitas_jembatan_kg':32000})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=master)),patch.object(rust_reader,'baca',AsyncMock(return_value=local)),patch.object(service,'pihak_pilihan',AsyncMock(return_value=([N(id=7,nama_pelanggan='Pelanggan sama')],[N(id=8,nama_pelanggan='Pelanggan sama')])) )as choice:
   raw,reader=await dao.formulir(N(),N(),'RETUR_PELANGGAN');self.assertEqual(choice.await_args.args[1],logic.RETUR_MASUK);self.assertEqual(choice.await_args.kwargs,{})
  out=project(dict(context={},raw=raw,kind=rule.kode,settings=raw['settings']))['formulir'];self.assertEqual(out['pihak_field'],'supplier_id');self.assertEqual(out['pihak_label'],'Pelanggan');self.assertEqual(out['tara_isian'],'');self.assertEqual([x['id']for x in out['pihak']],['7','8']);self.assertEqual(out['kode_perkiraan'],'RTP-UJI');self.assertEqual(reader,'laravel-rust-local/native-policy')
 async def test_wrong_direction_never_returns_contacts(self):
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:logic.JENIS_PETA['GABAH_KERING']))),patch.object(rust_reader,'baca',AsyncMock(return_value=None)),patch.object(service,'pihak_pilihan',AsyncMock())as read:
   with self.assertRaises(service.LayananError):await dao.formulir(N(),N(),'GABAH_KERING')
   read.assert_not_awaited()
 async def test_selection_follows_authorized_dynamic_master_only(self):
  a=logic.JENIS_PETA['RETUR_PELANGGAN'];b=logic.JENIS_PETA['GABAH_KERING'];master=N(daftar=lambda **kw:[a,b],peta={a.kode:a,b.kode:b})
  with patch.object(dao.master_baca,'baca',AsyncMock(return_value=master)),patch.object(dao.setelan,'semua',AsyncMock(return_value={})):
   raw,reader=await dao.formulir(N(),N(),None)
  d=project(dict(context={},raw=raw,kind=None,settings={}))
  self.assertEqual([p['kode']for p in d['pilihan']],['RETUR_PELANGGAN'])
 def test_return_preview_prefix_and_no_stock_or_number_allocation(self):
  now=datetime(2026,12,13);p=rust_reader.parameters(N(id=1,role='PETUGAS',token_version=1,perangkat_kode='UJI'),now);self.assertEqual(p['kode_prefix'],'RTP-20261213-UJI-')
  raw=dict(contract=1,kendaraan_sejarah=[],kendaraan_master=[],sopir=[],aliases=[],nomor_terpakai=['RTP-20261213-UJI-002'])
  out=rust_reader.project(raw,p,now);self.assertEqual(out['kode'],'RTP-20261213-UJI-003')
if __name__=='__main__':unittest.main()
