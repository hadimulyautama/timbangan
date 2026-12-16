import ast,copy,json,os,subprocess,unittest
from types import SimpleNamespace as N
from pathlib import Path
from unittest.mock import AsyncMock,patch,MagicMock
from app.timbangan import service,logic
from app.timbangan.timbang_kedua.business import use_cases,services,native_context
from app.timbangan.timbang_kedua.persistence import dao,repositories,rust_reader
from app.timbangan.timbang_kedua.presentation import controllers
from app.timbangan.antrean.business.services import SesiBerubah
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganMuatan
class SecondUI(unittest.IsolatedAsyncioTestCase):
 async def test_real_http_auth_json_and_native_html_unchanged(self):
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
   r=await c.get('/timbangan/api/v1/timbang-kedua/1');self.assertEqual(r.status_code,401);self.assertEqual(r.json()['code'],'SESSION_EXPIRED');self.assertEqual(r.headers['cache-control'],'no-store')
   r=await c.post('/timbangan/tiket/1/pratinjau',headers={'x-teraflow-scope':'old'},data={});self.assertEqual(r.status_code,401);self.assertIn('application/json',r.headers['content-type'])
   self.assertEqual((await c.get('/timbangan/tiket/1')).status_code,303)
   self.assertEqual((await c.post('/timbangan/tiket/1/pratinjau',data={})).status_code,303)
 async def test_scope_guard_before_reads_and_revocation_before_serialization(self):
  a=N(id=1,nama='Synthetic',role='PETUGAS',role_label='Petugas',is_admin=False)
  req=N(headers={'x-teraflow-scope':'foreign'},cookies={},query_params={})
  with patch.object(use_cases,'read',AsyncMock())as read:
   with self.assertRaises(SesiBerubah):await use_cases.form(req,a,N(),1,'v')
   read.assert_not_awaited()
  req.headers={}
  with patch.object(use_cases,'read',AsyncMock(return_value=(None,'native'))),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=N(**{**vars(a),'role':'ADMIN'}))):
   with self.assertRaises(SesiBerubah):await use_cases.form(req,a,N(),1,'v')
 async def test_missing_and_unsupported_safe_redirect(self):
  a=N(id=1,nama='Synthetic',role='PETUGAS',role_label='Petugas',is_admin=False);req=N(headers={},cookies={},query_params={'kembali':'https://foreign/'})
  with patch.object(use_cases,'read',AsyncMock(return_value=(None,'native'))),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=a)):
   d,_=await use_cases.form(req,a,N(),7,'v');self.assertIsNone(d['formulir']);self.assertTrue(d['redirect'].startswith('/timbangan/tiket?'));self.assertEqual(d['zona'],'Asia/Jakarta')
  b=N(trx=N(arah='KELUAR'))
  with patch.object(use_cases,'read',AsyncMock(return_value=(b,'native'))),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=a)):
   d,_=await use_cases.form(req,a,N(),7,'v');self.assertEqual(d['redirect'],'/timbangan/tiket/7?mode=native&kembali=%2Ftimbangan%2Ftiket')
 async def test_reader_missing_is_not_transport_fallback(self):
  with patch.object(repositories,'rust_read',AsyncMock(return_value=(None,))),patch.object(service,'ambil_transaksi',AsyncMock())as native:
   self.assertEqual(await repositories.read(N(),N(),7),(None,'laravel-rust-second/native-policy'));native.assert_not_awaited()
  with patch.object(repositories,'rust_read',AsyncMock(return_value=None)),patch.object(service,'ambil_transaksi',AsyncMock(return_value='canonical'))as native:
   self.assertEqual(await repositories.read(N(),N(),7),('canonical','native'));native.assert_awaited_once()
 def test_feature_off_independent_of_first_and_invalid_projection(self):
  dist=MagicMock();dist.__truediv__.return_value.is_file.return_value=True
  with patch.object(controllers,'DIST',dist),patch.dict(os.environ,{'TERAFLOW_REACT_TIMBANG_KEDUA':'0','TERAFLOW_REACT_BARANG_MASUK':'1'}):
   self.assertFalse(controllers.siap());os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1';self.assertTrue(controllers.siap())
  for raw in [{},{'state':'missing','ticket':{}},{'state':'native','ticket':{'id':1}},{'state':'form','ticket':{}}]:
   with self.assertRaises(ValueError):dao.decode(raw,1)
 def test_native_get_context_and_all_writers_source_parity(self):
  root=Path(__file__).resolve().parents[1];old=ast.parse(subprocess.check_output(['git','show','07b48cb23139427002552860f7ae6e8243dd7d94:app/timbangan/routes/pos.py'],cwd=root,text=True));new=ast.parse((root/'app/timbangan/routes/pos.py').read_text())
  oldf={x.name:x for x in old.body if isinstance(x,ast.AsyncFunctionDef)};newf={x.name:x for x in new.body if isinstance(x,ast.AsyncFunctionDef)}
  for name in ['simpan_timbang_pertama','simpan_timbang_kedua','tutup_paksa_tiket','buat_partai','lanjut_partai','hapus_penimbangan']:
   self.assertEqual(ast.dump(oldf[name]),ast.dump(newf[name]),name)
  original=oldf['form_timbang_kedua'].body;start=next(i for i,n in enumerate(original) if isinstance(n,ast.Assign)and isinstance(n.targets[0],ast.Name)and n.targets[0].id=='aturan');expected=copy.deepcopy(original[start:]);render=expected[-1].value;expected[-1].value=ast.Call(func=ast.Name(id='dict',ctx=ast.Load()),args=[],keywords=render.keywords)
  actual=ast.parse((root/'app/timbangan/timbang_kedua/business/native_context.py').read_text()).body[-1].body[1:]
  self.assertEqual(ast.dump(ast.Module(body=expected,type_ignores=[])),ast.dump(ast.Module(body=actual,type_ignores=[])))
