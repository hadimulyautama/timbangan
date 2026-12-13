"""New HTTP boundary and Native fallback; no writer/device/provider calls."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch
from app.timbangan import web,logic
from app.timbangan.models import TimbanganAkun
from app.timbangan.pengiriman_ui.persistence import dao

class ShippingUiTests(unittest.IsolatedAsyncioTestCase):
 async def test_new_real_http_handlers_preserve_json_auth_and_service_failure(self):
  import httpx
  from fastapi import FastAPI
  from sqlalchemy.exc import DBAPIError
  from app.timbangan.security import butuh_akun,ButuhLogin,AksesDitolak
  from app.timbangan.db import get_db
  from app.timbangan.routes import _muat_setelan
  app=FastAPI();web.pasang(app)
  async def no_db():yield object()
  async def metadata():return None
  app.dependency_overrides[get_db]=no_db;app.dependency_overrides[_muat_setelan]=metadata
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic.invalid',follow_redirects=False)as client:
   for failure,status,code in [(ButuhLogin(),401,'SESSION_EXPIRED'),(AksesDitolak('Synthetic'),403,'ACCESS_DENIED'),(DBAPIError('synthetic',{},Exception('synthetic')),503,'READ_UNAVAILABLE')]:
    async def denied():raise failure
    app.dependency_overrides[butuh_akun]=denied
    for method,path in [('GET','formulir'),('POST','periksa-isian')]:
     res=await client.request(method,'/timbangan/api/v1/pengiriman-ui/'+path,json={}if method=='POST'else None)
     self.assertEqual(res.status_code,status);self.assertEqual(res.json()['code'],code);self.assertIn('application/json',res.headers['content-type']);self.assertIn('no-store',res.headers['cache-control'])
 async def test_unavailable_rust_uses_only_canonical_shipping_inputs(self):
  a=TimbanganAkun(id=1,username='synthetic',nama='Synthetic',role='PETUGAS',perangkat_kode='UJI',token_version=1)
  rule=logic.JENIS_PETA['PENGIRIMAN']
  with patch('app.timbangan.pengiriman_ui.persistence.rust_reader.baca',AsyncMock(return_value=None)),patch('app.timbangan.master_baca.baca',AsyncMock(return_value=None)),patch('app.timbangan.service.aturan_untuk',AsyncMock(return_value=rule)),patch('app.timbangan.service.kode_baru',AsyncMock(return_value='KLR-PREVIEW')),patch('app.timbangan.service.kendaraan_pilihan',AsyncMock(return_value=[NS(nomor_polisi='AD 1234 XY',sopir_terakhir='Synthetic')])),patch('app.timbangan.sopir.daftar_pilihan',AsyncMock(return_value=[])),patch('app.timbangan.service.pihak_pilihan',AsyncMock(side_effect=AssertionError('No supplier/customer read'))),patch('app.timbangan.service.tara_disarankan',AsyncMock(side_effect=AssertionError('No first-weigh tare'))),patch('app.timbangan.klien_produksi.muatan_pengiriman',AsyncMock(side_effect=AssertionError('No first-weigh provider read'))):
   raw,source=await dao.formulir(object(),a)
   self.assertEqual(source,'native');self.assertEqual(set(raw),{'rule','kode','kunci','waktu','kendaraan','sopir'});self.assertEqual(raw['rule'].arah,'KELUAR')
