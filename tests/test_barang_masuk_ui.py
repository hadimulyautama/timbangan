"""Delta UI tests only. No real DB, writer, device or provider calls."""
import unittest,ast,json
from pathlib import Path
from types import SimpleNamespace as NS
from datetime import datetime
from unittest.mock import AsyncMock,patch
from starlette.requests import Request
from app.timbangan.models import TimbanganAkun
from app.timbangan import logic,web
from app.timbangan.barang_masuk.business import use_cases
from app.timbangan.barang_masuk.persistence import dao
from app.timbangan.barang_masuk.presentation import controllers
from app.timbangan.antrean.business.services import SesiBerubah

def actor(ident=1,role='PETUGAS'):
    return TimbanganAkun(id=ident,akun_id=ident,nama='Operator sintetis',username='uji'+str(ident),role=role,perangkat_kode='UJI')
def request(path='/timbangan/api/v1/barang-masuk/formulir/GABAH_KERING'):
    r=Request({'type':'http','scheme':'http','server':('synthetic.invalid',80),'client':('127.0.0.1',1),'method':'GET','path':path,'query_string':b'','headers':[]})
    r.state.akun=actor()
    return r

class InboundUiTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_canonical_form_inputs_master_and_native_fallback(self):
        a=actor();rule=logic.JENIS_PETA['GABAH_KERING'];supplier=NS(id=7,nama_supplier='Pemasok sintetis')
        mocks={'aturan_untuk':AsyncMock(return_value=rule),'tara_disarankan':AsyncMock(return_value=(.25,None)),'pihak_pilihan':AsyncMock(return_value=([supplier],[])),'kode_baru':AsyncMock(return_value='PERKIRAAN-UJI'),'kendaraan_pilihan':AsyncMock(return_value=[NS(nomor_polisi='UJI 123 AB',sopir_terakhir='Sopir sintetis')])}
        from contextlib import ExitStack
        with ExitStack() as stack:
            stack.enter_context(patch('app.timbangan.master_baca.baca',AsyncMock(return_value=None)))
            for name,m in mocks.items():stack.enter_context(patch('app.timbangan.service.'+name,m))
            stack.enter_context(patch('app.timbangan.sopir.daftar_pilihan',AsyncMock(return_value=[])))
            raw,master=await dao.formulir(object(),a,'GABAH_KERING')
        with patch.object(use_cases.repositories,'formulir',AsyncMock(return_value=(raw,master))),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=a)),patch.object(use_cases,'scope',lambda r,a:str(a.id)+':'+a.role):
            data,reader=await use_cases.baca(request(),a,object(),'GABAH_KERING')
        from app.timbangan.barang_masuk.presentation.serializers import project
        data=project(data)
        f=data['formulir'];self.assertEqual(f['pihak'],[dict(id='7',nama='Pemasok sintetis',kelompok='Sering datang')]);self.assertEqual(f['tara_isian'],'0.2500');self.assertEqual(f['kode_perkiraan'],'PERKIRAAN-UJI');self.assertEqual(reader,'native')
        self.assertEqual(mocks['kode_baru'].await_count,1)
        self.assertEqual(mocks['pihak_pilihan'].await_args.args[1],logic.MASUK)
        with patch.dict('os.environ',{'TERAFLOW_REACT_BARANG_MASUK_UI':'0'}):self.assertFalse(controllers.siap())

    async def test_revoked_session_and_wrong_scope_never_return_form_data(self):
        a=actor()
        with patch.object(use_cases,'scope',lambda r,a:str(a.id)+':'+a.role),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=actor(2))),patch.object(use_cases.repositories,'pilihan',AsyncMock(return_value=([],None))):
            with self.assertRaises(SesiBerubah):await use_cases.baca(request(),a,object())
        r=request();r.scope['headers']=[(b'x-teraflow-scope',b'other-company')]
        with patch.object(use_cases,'scope',lambda r,a:str(a.id)+':'+a.role),patch.object(use_cases.repositories,'pilihan',AsyncMock()) as read:
            with self.assertRaises(SesiBerubah):await use_cases.baca(r,a,object())
            read.assert_not_awaited()

    async def test_real_http_auth_error_handlers_for_new_read_routes_native_post_unchanged(self):
        import httpx
        from fastapi import FastAPI
        from sqlalchemy.exc import DBAPIError
        from app.timbangan.security import butuh_akun,ButuhLogin,AksesDitolak
        from app.timbangan.db import get_db
        from app.timbangan.routes import _muat_setelan
        app=FastAPI();web.pasang(app)
        async def no_db():yield object()
        async def no_metadata():return None
        app.dependency_overrides[get_db]=no_db;app.dependency_overrides[_muat_setelan]=no_metadata
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic.invalid',follow_redirects=False) as client:
            for failure,status,code in [(ButuhLogin(),401,'SESSION_EXPIRED'),(AksesDitolak('Sintetis'),403,'ACCESS_DENIED'),(DBAPIError('synthetic',{},Exception('synthetic')),503,'READ_UNAVAILABLE')]:
                async def denied():raise failure
                app.dependency_overrides[butuh_akun]=denied
                for path in ('/timbangan/api/v1/barang-masuk/pilihan','/timbangan/api/v1/barang-masuk/formulir/GABAH_KERING','/timbangan/api/v1/barang-masuk/detail/7'):
                    response=await client.get(path);self.assertEqual(response.status_code,status);self.assertEqual(response.json()['code'],code)
                legacy=await client.get('/timbangan/timbang/GABAH_KERING')
                self.assertEqual(legacy.status_code,303 if status==401 else 403 if status==403 else 500)
                if status==401:
                    post=await client.post('/timbangan/timbang/GABAH_KERING',data={'berat_kg':'12345','kunci':'synthetic'})
                    self.assertEqual(post.status_code,303)



class BackendAdviceTests(unittest.IsolatedAsyncioTestCase):
    def test_parser_limits_and_normalization_are_backend_owned_without_persistence(self):
        from app.timbangan.barang_masuk.business.services import periksa
        good=periksa(dict(berat_kg='13.600,125',nomor_polisi='UJI123AB',jumlah_karung='0',tara_per_karung_kg='0,250'))
        self.assertEqual(good['normalized']['nomor_polisi'],'UJI 123 AB')
        self.assertIn('kelipatan',good['warnings']['berat_kg']);self.assertNotIn('tara_per_karung_kg',good['warnings'])
        self.assertFalse(good['errors'])
        bad=periksa(dict(berat_kg='nan',nomor_polisi='???',jumlah_karung='1,5'))
        self.assertEqual(set(bad['errors']),{'berat_kg','nomor_polisi','jumlah_karung'})
    async def test_real_http_preview_auth_and_payload_guard(self):
        import httpx
        from fastapi import FastAPI
        from app.timbangan.security import butuh_akun,ButuhLogin,AksesDitolak
        from app.timbangan.routes import _muat_setelan
        app=FastAPI();web.pasang(app)
        async def metadata():return None
        app.dependency_overrides[_muat_setelan]=metadata
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic.invalid',follow_redirects=False) as client:
            for failure,status in ((ButuhLogin(),401),(AksesDitolak('Sintetis'),403)):
                async def denied():raise failure
                app.dependency_overrides[butuh_akun]=denied
                response=await client.post('/timbangan/api/v1/barang-masuk/periksa-isian',json={'berat_kg':'15000'})
                self.assertEqual(response.status_code,status);self.assertIn('application/json',response.headers['content-type'])
            a=actor()
            async def allowed():return a
            app.dependency_overrides[butuh_akun]=allowed
            with patch.object(use_cases,'scope',lambda r,a:'synthetic-scope'),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=a)):
                r=await client.post('/timbangan/api/v1/barang-masuk/periksa-isian',json={'berat_kg':'13.600,125'},headers={'X-TeraFlow-Scope':'synthetic-scope'})
                self.assertEqual(r.status_code,200);self.assertEqual(r.json()['scope'],'synthetic-scope');self.assertIn('berat_kg',r.json()['warnings'])
                wrong=await client.post('/timbangan/api/v1/barang-masuk/periksa-isian',json={'berat_kg':'1'},headers={'X-TeraFlow-Scope':'other-company'})
                self.assertEqual(wrong.status_code,409)
                extra=await client.post('/timbangan/api/v1/barang-masuk/periksa-isian',json={'buat_tiket':True})
                self.assertEqual(extra.status_code,422)
