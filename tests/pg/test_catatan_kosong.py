"""Catatan kosong memakai hitungan yang sudah ada, tetap segar pada GET baru."""
import json
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import insert, text

from app.timbangan import service
from app.timbangan.db import hari_ini
from app.timbangan.main import app
from app.timbangan.models import TimbanganTransaksi
from app.timbangan.routes import transaksi
from app.timbangan.security import NAMA_COOKIE, buat_token
from hmu_core import Perusahaan, ProdukAplikasiPerusahaan
from hmu_identitas.ruang_data import KUNCI, pasang_pagar
from tests.pg.test_batas_laporan_pg import isi

pytestmark = pytest.mark.asyncio


async def siapkan(mesin, monkeypatch):
    data = await isi(mesin, 60)
    today = hari_ini()
    room = '00000000-0000-4000-8000-000000000031'
    async with mesin() as db:
        db.add(Perusahaan(id=31, kode='catatan-uji', nama='Perusahaan Sintetis'))
        await db.flush()
        db.add(ProdukAplikasiPerusahaan(company_id=31, produk='teraflow', aktif=True, warisan=True))
        await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),
                         {'k': KUNCI, 'v': json.dumps(dict(company_id=31, ruang_id=room, sesi_lama_sampai=0))})
        await db.execute(text('UPDATE timbangan_transaksi SET tanggal=:day'), {'day': today})
        await db.commit()
    monkeypatch.setenv('HMU_COMPANY_ID', '31')
    monkeypatch.setenv('HMU_RUANG_DATA', room)
    monkeypatch.setenv('HMU_SESI_LAMA_SAMPAI', '0')
    pasang_pagar(mesin.kw['bind'], wajib=True)
    return data, today


def tangkap(monkeypatch):
    hasil = []
    asli = transaksi.render
    def render(request, nama, **ctx):
        hasil.append(dict(total=ctx['total'], ids=[b.trx.id for b in ctx['baris']],
                          halaman=ctx['halaman'], dari=ctx['f'].dari, sampai=ctx['f'].sampai,
                          pencarian_lama=ctx['pencarian_lama'], belum_ada=ctx['belum_ada']))
        return asli(request, nama, **ctx)
    monkeypatch.setattr(transaksi, 'render', render)
    return hasil


@pytest.mark.parametrize('role', [0, 1, 2])
async def test_filter_kosong_tidak_mengulangi_pencarian_dan_tetap_punya_jalur_lama(mesin, monkeypatch, role):
    data, today = await siapkan(mesin, monkeypatch)
    hasil = tangkap(monkeypatch)
    async def tidak_boleh_dibaca(*args, **kwargs):
        raise AssertionError('Daftar kosong menjalankan pembacaan daftar sekali lagi')
    monkeypatch.setattr(service, 'daftar_transaksi', tidak_boleh_dibaca)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://uji',
                                cookies={NAMA_COOKIE: buat_token(data['akun'][role].id)}) as c:
        r = await c.get('/timbangan/transaksi?cari=TAK-ADA-PADA-FIXTURE&hal=9999')
    assert r.status_code == 200
    assert hasil[-1]['total'] == 0 and hasil[-1]['ids'] == [] and hasil[-1]['halaman'] == 1
    assert hasil[-1]['dari'] == today-timedelta(days=13) and hasil[-1]['sampai'] == today
    assert hasil[-1]['belum_ada'] is False and hasil[-1]['pencarian_lama']
    assert 'TAK-ADA-PADA-FIXTURE' in hasil[-1]['pencarian_lama']['url']


async def test_arsip_benar_benar_kosong_berbeda_dari_filter_kosong(mesin, monkeypatch):
    data, _ = await siapkan(mesin, monkeypatch)
    async with mesin() as db:
        await db.execute(text('TRUNCATE timbangan_transaksi RESTART IDENTITY CASCADE'))
        await db.commit()
    hasil = tangkap(monkeypatch)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://uji',
                                cookies={NAMA_COOKIE: buat_token(data['akun'][2].id)}) as c:
        r = await c.get('/timbangan/transaksi')
    assert r.status_code == 200
    assert hasil[-1]['belum_ada'] is True and hasil[-1]['pencarian_lama'] is None


async def test_commit_setelah_hitungan_muncul_di_get_berikutnya(mesin, monkeypatch):
    data, today = await siapkan(mesin, monkeypatch)
    hasil = tangkap(monkeypatch)
    asli = service.hitung_transaksi
    bukti = {}
    async def hitung(db, f):
        jumlah = await asli(db, f)
        if f.cari == 'TIKET-KOMIT-TERLAMBAT' and not bukti:
            bukti['isolation'] = await db.scalar(text('SHOW transaction_isolation'))
            assert jumlah == 0
            async with mesin() as penulis_fixture:
                row = dict((await penulis_fixture.execute(text('SELECT * FROM timbangan_transaksi WHERE id=2'))).mappings().one())
                row.pop('id')
                row.update(kode=f.cari, kunci_kiriman=None, tanggal=today)
                # Snapshot fixture, bukan menjalankan alat atau transaksi bisnis.
                await penulis_fixture.execute(insert(TimbanganTransaksi.__table__), row)
                await penulis_fixture.commit()
        return jumlah
    monkeypatch.setattr(service, 'hitung_transaksi', hitung)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://uji',
                                cookies={NAMA_COOKIE: buat_token(data['akun'][2].id)}) as c:
        first = await c.get('/timbangan/transaksi?cari=TIKET-KOMIT-TERLAMBAT')
        second = await c.get('/timbangan/transaksi?cari=TIKET-KOMIT-TERLAMBAT')
    assert bukti['isolation'] == 'read committed'
    assert first.status_code == second.status_code == 200
    assert hasil[0]['total'] == 0 and hasil[0]['ids'] == []
    assert hasil[1]['total'] == 1 and len(hasil[1]['ids']) == 1
