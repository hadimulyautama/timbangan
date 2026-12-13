"""Delta-only canonical Beranda projection; no database, writer or device tests."""
import ast
import asyncio
import copy
import json
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from starlette.requests import Request
from app.timbangan import logic, web
from app.timbangan.models import TimbanganAkun
from app.timbangan.beranda.business import services, use_cases
from app.timbangan.beranda.persistence import dao
from app.timbangan.beranda.presentation import controllers
from app.timbangan.antrean.business.services import SesiBerubah
from sqlalchemy.exc import SQLAlchemyError
ROOT=Path(__file__).resolve().parents[1]

def actor(ident=1,role='PETUGAS'):
    return TimbanganAkun(id=ident,nama='Operator sintetis '+str(ident),username='uji'+str(ident),role=role,perangkat_kode='UJI')

def fixture():
    kinds=[copy.copy(j) for j in logic.JENIS_AWAL]
    kinds=[j for j in kinds if j.kode!='BERAS_PK']
    kinds.append(NS(kode='DINAMIS_UJI',nama='Komoditas sintetis baru',arah='MASUK'))
    groups={}
    for j in kinds:groups.setdefault(j.arah,[]).append(j)
    def ticket(ident,partai=False):
        t=NS(id=ident,kode='UJI-'+str(ident),partai=partai,jasa=ident==1,arah='MASUK',jenis_kode='GABAH_KERING',nomor_polisi=None if partai else 'UJI 123 AB',status_tiket='TERBUKA',status_kontrol='NORMAL',selesai=False,timbang1_kg=12345.678,timbang1_waktu=datetime(2026,12,13,8),timbang1_waktu_sistem=datetime(2026,12,13,8),timbang2_waktu=None,created_at=datetime(2026,12,13,8),tanggal=date(2026,12,13),penimbangan=[NS(berat_kg=12345.678)],berat_barang_kg=None)
        return NS(trx=t,pihak_tampil='Pihak sintetis '+str(ident))
    truck,partai=ticket(1),ticket(2,True)
    closed=ticket(3);closed.trx.selesai=True;closed.trx.status_tiket='SELESAI';closed.trx.berat_barang_kg=12000.125
    return dict(terbuka=[truck,partai],kelompok={'truk':[truck],'partai':[partai]},jumlah_antrean={'truk':1,'partai':2},hari_lokal=date(2026,12,13),NAMA_JENIS={j.kode:j.nama for j in kinds},hari_ini_daftar=[closed,partai],menganggur={1},per_arah=groups,jenis_jasa=[j for j in kinds if j.arah=='MASUK' and getattr(j,'boleh_jasa',False)],peta=logic.JENIS_PETA)

def request():
    r=Request({'type':'http','scheme':'http','server':('synthetic.invalid',80),'client':('127.0.0.1',1),'method':'GET','path':'/timbangan/','query_string':b'','headers':[]})
    r.state.akun=actor();r.state.jumlah_tiket=3
    return r

class BerandaTests(unittest.IsolatedAsyncioTestCase):
    def test_all_cards_options_and_ticket_text_match_native_template(self):
        ctx=fixture();model=services.project(ctx);html=web.render(request(),'beranda.html',**ctx).body.decode()
        self.assertEqual([c['key'] for c in model['cards']],['masuk','jasa','partai','pengiriman','transfer','retur','bebas'])
        for c in model['cards']:
            self.assertIn(c['label'],html)
            for o in c['options']:
                self.assertIn('href="'+o['href']+'"',html)
        self.assertNotIn('/timbangan/timbang/BERAS_PK',html)
        self.assertIn('/timbangan/timbang/DINAMIS_UJI',html)
        self.assertEqual(model['counts'],{'truk':1,'partai':2})
        for t in model['waiting']['truk']+model['waiting']['partai']+model['recent']:
            self.assertIn('href="'+t['href']+'"',html)
            for line in t['lines']:
                self.assertIn(line,html)
            self.assertIn(t['emphasis'],html)
        self.assertIn('12.345,678 kg sementara',model['waiting']['partai'][0]['lines'][1])
        self.assertEqual(model['recent'][0]['emphasis'],'12.000,125 kg')
        empty=fixture();empty.update(per_arah={},jenis_jasa=[],kelompok={'truk':[],'partai':[]},hari_ini_daftar=[],jumlah_antrean={'truk':0,'partai':0})
        self.assertEqual([c['key'] for c in services.project(empty)['cards']],['pengiriman'])

    async def test_same_canonical_read_calls_and_native_fallback(self):
        ctx=fixture();kinds=[j for rows in ctx['per_arah'].values()for j in rows]
        mocks={name:AsyncMock(return_value=value) for name,value in {
          'jumlah_antrean':ctx['jumlah_antrean'],'halaman_antrean':[], 'daftar_transaksi':ctx['hari_ini_daftar'],'daftar_jenis':kinds,
          'id_menganggur_pada_halaman':set(),'daftar_jenis_jasa':ctx['jenis_jasa'],'peta_aturan':ctx['peta']}.items()}
        mocks['halaman_antrean'].side_effect=[ctx['kelompok']['truk'],ctx['kelompok']['partai']]
        from contextlib import ExitStack
        with ExitStack()as stack:
            stack.enter_context(patch('app.timbangan.master_baca.baca',AsyncMock(return_value=None)))
            for name,m in mocks.items():stack.enter_context(patch('app.timbangan.service.'+name,m))
            result,master=await dao.model(object(),actor())
        self.assertIsNone(master);self.assertEqual(result['kelompok'],ctx['kelompok'])
        self.assertEqual(mocks['halaman_antrean'].await_args_list[0].kwargs,{'batas':2})
        self.assertEqual(mocks['halaman_antrean'].await_args_list[1].kwargs,{'batas':1})
        self.assertEqual(mocks['daftar_transaksi'].await_args.kwargs,{'batas':8})
        self.assertEqual({n:m.await_count for n,m in mocks.items()},{'jumlah_antrean':1,'halaman_antrean':2,'daftar_transaksi':1,'daftar_jenis':2,'id_menganggur_pada_halaman':1,'daftar_jenis_jasa':1,'peta_aturan':1})
        with patch.dict('os.environ',{'TERAFLOW_REACT_BERANDA':'0'}):self.assertFalse(controllers.siap())

    async def test_scope_role_change_and_read_failure_do_not_leak_stale_data(self):
        r=request();a=actor();ctx=fixture()
        def stamp(r,a):return str(a.id)+':'+a.role
        with patch.object(use_cases,'scope',stamp),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=a)),patch.object(use_cases.repositories,'baca',AsyncMock(return_value=(ctx,None)))as read:
            data,_=await use_cases.baca(r,a,object());self.assertNotIn('/timbangan/laporan',[n['href'] for n in data['navigasi']]);self.assertEqual(data['akun'],'1');read.assert_awaited_once()
            r2=request();r2.scope['headers']=[(b'x-teraflow-scope',b'other-company')]
            with self.assertRaises(SesiBerubah):await use_cases.baca(r2,a,object())
            self.assertEqual(read.await_count,1)
        for failure in (None,SQLAlchemyError('synthetic read error')):
            read=AsyncMock(return_value=(ctx,None),side_effect=failure)
            with patch.object(use_cases,'scope',stamp),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=actor(2,'ADMIN'))),patch.object(use_cases.repositories,'baca',read):
                with self.assertRaises(SesiBerubah):await use_cases.baca(r,a,object())
        with patch.object(use_cases,'scope',stamp),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=actor(2,'ADMIN'))),patch.object(use_cases.repositories,'baca',AsyncMock(return_value=(ctx,object()))):
            data,reader=await use_cases.baca(r,actor(2,'ADMIN'),object());self.assertIn('/timbangan/laporan',[n['href']for n in data['navigasi']]);self.assertIn('laravel-rust-master',reader)

    async def test_real_http_error_handlers_cover_home_without_changing_native_pages(self):
        from fastapi import FastAPI
        import httpx
        from app.timbangan.security import butuh_akun, ButuhLogin, AksesDitolak
        from app.timbangan.db import get_db
        from app.timbangan.routes import _muat_setelan
        from sqlalchemy.exc import DBAPIError
        app=FastAPI();web.pasang(app)
        async def no_db():yield object()
        async def no_metadata():return None
        app.dependency_overrides[get_db]=no_db
        app.dependency_overrides[_muat_setelan]=no_metadata
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic.invalid',follow_redirects=False)as client:
            cases=[(ButuhLogin(),401,'SESSION_EXPIRED'),(AksesDitolak('Penolakan sintetis'),403,'ACCESS_DENIED'),(DBAPIError('synthetic read',{},Exception('fixture database error')),503,'READ_UNAVAILABLE')]
            for failure,status,code in cases:
                async def denied():raise failure
                app.dependency_overrides[butuh_akun]=denied
                with self.subTest(status=status):
                    for path in ('/timbangan/api/v1/beranda','/timbangan/api/v1/riwayat'):
                        response=await client.get(path)
                        self.assertEqual(response.status_code,status)
                        self.assertEqual(response.json()['code'],code)
                        self.assertEqual(response.headers['cache-control'],'no-store')
                        self.assertNotIn('location',response.headers)
                    native=await client.get('/timbangan/')
                    self.assertEqual(native.status_code,303 if status==401 else 403 if status==403 else 500)
                    self.assertTrue('location' in native.headers if status==401 else native.headers['content-type'].startswith('text/html'))

if __name__=='__main__':unittest.main()
