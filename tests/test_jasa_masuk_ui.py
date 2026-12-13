import asyncio,unittest
from types import SimpleNamespace as N
from datetime import datetime
from decimal import Decimal
from unittest.mock import AsyncMock,patch
from fastapi import FastAPI
import httpx
from app.timbangan import logic,service
from app.timbangan.jasa_masuk.persistence import dao,rust_reader
from app.timbangan.jasa_masuk.presentation.serializers import project

class JasaUI(unittest.IsolatedAsyncioTestCase):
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
   r=await c.get('/timbangan/api/v1/jasa-masuk/formulir/GABAH_KERING');self.assertEqual(r.status_code,401);self.assertIn('application/json',r.headers['content-type'])
   r=await c.get('/timbangan/jasa/GABAH_KERING');self.assertIn(r.status_code,(302,303,307))
 async def test_only_customers_and_existing_order_reader_are_used(self):
  rule=logic.JENIS_PETA['GABAH_KERING'];master=N(aturan=lambda k:rule,tara={rule.kode:Decimal('.25')})
  local=dict(kode='MSK-UJI',kunci='test',waktu=datetime(2026,12,13),kendaraan=[],sopir=[])
  with patch.object(dao.setelan,'semua',AsyncMock(return_value={'kapasitas_jembatan_kg':32000})),patch.object(dao.master_baca,'baca',AsyncMock(return_value=master)),patch.object(rust_reader,'baca',AsyncMock(return_value=local)),patch.object(service,'pihak_pilihan',AsyncMock(return_value=([N(id=7,nama_pelanggan='Pemilik sama')],[N(id=8,nama_pelanggan='Pemilik sama')])) )as choice,patch.object(service,'pesanan_jasa_semua_berjalan',AsyncMock(return_value=[N(id=9,kode='JS-UJI',nama_pelanggan='Pemilik sama',berat_kg=Decimal('800.25'),truk=2)])):
   raw,reader=await dao.formulir(N(),N(),'GABAH_KERING');self.assertEqual(choice.await_args.args[1],rule.arah);self.assertEqual(choice.await_args.kwargs,{'jasa':True})
  out=project(dict(context={},raw=raw,kind=rule.kode,settings=raw['settings']))['formulir'];self.assertEqual(out['kapasitas'],'32.000 kg');self.assertTrue(out['jasa']);self.assertEqual([x['id']for x in out['pihak']],['7','8']);self.assertEqual(out['pesanan'],[dict(id='9',label='JS-UJI · Pemilik sama · 800 kg · 2 truk')]);self.assertEqual(reader,'laravel-rust-local/native-policy')
 async def test_closed_kind_cannot_return_options(self):
  with patch.object(rust_reader,'baca',AsyncMock(return_value=None)),patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:logic.JENIS_PETA['PENGIRIMAN']))),patch.object(service,'pihak_pilihan',AsyncMock())as choice:
   with self.assertRaises(service.LayananError):await dao.formulir(N(),N(),'PENGIRIMAN')
   choice.assert_not_called()
 def test_local_projection_is_strict_and_preview_does_not_allocate(self):
  now=datetime(2026,12,13);p=dict(kode_prefix='MSK-20261213-UJI-');raw=dict(contract=1,kendaraan_sejarah=[],kendaraan_master=[],sopir=[],aliases=[],nomor_terpakai=['MSK-20261213-UJI-002'])
  out=rust_reader.project(raw,p,now);self.assertEqual(out['kode'],'MSK-20261213-UJI-003');self.assertNotIn('rule',out)
  with self.assertRaises(ValueError):rust_reader.project(dict(raw,pesanan=[]),p,now)
if __name__=='__main__':unittest.main()
