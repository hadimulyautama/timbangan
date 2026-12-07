"""Kontrak acuan HTTP tetap nama saja; fallback tidak menyaring pelanggan nonaktif."""
import pytest
from app import database
from app.models import Pelanggan, Supplier
from app.timbangan.models import TimbanganKendaraan
from test_web import app_uji, klien, login

@pytest.mark.asyncio
async def test_acuan_native_nama_status_dan_cache(klien):
    async with database.SessionLocal() as db:
        db.add_all([Pelanggan(nama_pelanggan='Tetap terlihat',status='nonaktif'), Supplier(nama_supplier='Tidak aktif',status='nonaktif'), TimbanganKendaraan(nomor_polisi='UJI 01',status='aktif')])
        await db.commit()
    await login(klien)
    r=await klien.get('/timbangan/acuan')
    assert r.status_code==200 and r.headers['cache-control']=='no-store'
    assert r.headers['x-teraflow-acuan-reader']=='native'
    data=r.json();assert set(data)=={'pukul','daftar'}
    assert [x['judul'] for x in data['daftar']]==['Pemasok','Pelanggan','Jenis barang','Kendaraan']
    assert 'Tetap terlihat' in data['daftar'][1]['isi']
    assert 'Tidak aktif' not in data['daftar'][0]['isi']
    assert 'UJI 01' in data['daftar'][3]['isi']
    assert all(isinstance(n,str) for x in data['daftar'] for n in x['isi'])

@pytest.mark.asyncio
async def test_acuan_tanpa_sesi_tidak_membaca_nama(klien):
    r=await klien.get('/timbangan/acuan',follow_redirects=False)
    assert r.status_code in (303,401) and 'Toko Uji' not in r.text
