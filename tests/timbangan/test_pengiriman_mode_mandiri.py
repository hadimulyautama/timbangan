"""Sakelar integrasi mati: Pengiriman selesai di TeraFlow tanpa PadiFlow.

Memakai aplikasi dan fixture resmi yang sama dengan uji siklus. Semua pintu
ke PadiFlow dibuat gagal keras, jadi satu panggilan saja menjatuhkan ujinya.
"""
import json
from uuid import uuid4

import pytest
from sqlalchemy import select, update

from app.timbangan import klien_produksi, service
from app.timbangan.models import TimbanganAkun, TimbanganAudit as Audit, TimbanganTransaksi as Ticket
from hmu_core import IntegrasiProdukPerusahaan as Integrasi
from test_cycle_writer_v2 import ctx, fields
from test_pengiriman_mandiri_tautan import final_count, first
from test_pengiriman_pertama_mandiri import count, headers

pytestmark = pytest.mark.asyncio


async def sakelar(c, aktif):
    async with c.S() as db:
        await db.execute(update(Integrasi).values(aktif=aktif))
        await db.commit()


@pytest.fixture
def tanpa_padiflow(monkeypatch):
    async def terlarang(*a, **k):
        raise AssertionError('Mode mandiri tidak boleh memanggil PadiFlow')
    monkeypatch.setattr(klien_produksi, '_minta', terlarang)


async def kirim(c, tid, **isi):
    key = str(uuid4())
    raw = dict(kunci=key, berat_kg='11796', aksi='selesai', isian_mandiri='1', **isi)
    return raw, await c.client.post(f'/timbangan/tiket/{tid}', data=raw, headers=headers(key))


@pytest.mark.parametrize('siklus', ['0', '1'])
async def test_selesai_dengan_karung_dan_tara_petugas(ctx, monkeypatch, tanpa_padiflow, siklus):
    c = ctx
    monkeypatch.setenv('TERAFLOW_SIKLUS_PENGIRIMAN_V2', siklus)
    tid, _ = await first(c)
    await sakelar(c, False)
    url = f'/timbangan/tiket/{tid}'
    layar = (await c.client.get(url)).text
    f = fields(layar)
    assert f['isian_mandiri'] == '1' and f['jumlah_karung'] == '' and f['tara_per_karung_kg'] == ''
    assert 'name="muatan_curah"' in layar and 'Muatan belum dapat dimuat' not in layar

    # Yang belum lengkap ditolak dengan sebabnya, dan tiketnya tetap terbuka.
    for isi, pesan in ((dict(tara_per_karung_kg='0,05'), 'Jumlah karung belum diisi'),
                       (dict(jumlah_karung='320'), 'Tara per karung belum diisi'),
                       (dict(jumlah_karung='320', muatan_curah='1'), 'Muatan curah tidak memakai')):
        _, r = await kirim(c, tid, **isi)
        assert r.status_code == 422 and pesan in r.text, r.text
    assert await final_count(c) == 0

    lengkap = dict(jumlah_karung='320', tara_per_karung_kg='0,05')
    lihat = await c.client.post(url + '/pratinjau', data=dict(berat_kg='11796', **lengkap))
    assert lihat.json()['tersedia'] and '8.000' in lihat.json()['nilai']['Berat barang'], lihat.text
    raw, r = await kirim(c, tid, **lengkap)
    assert r.json()['tersimpan'] and not r.json().get('peringatan'), r.text
    # Balasan pertama hilang: kiriman yang sama tidak menulis dua kali.
    ulang = await c.client.post(url, data=raw, headers=headers(raw['kunci']))
    assert ulang.json() == r.json()
    async with c.S() as db:
        t = await db.get(Ticket, tid)
        assert t.selesai and t.jumlah_karung == 320 and t.pengiriman_snapshot is None
        assert float(t.netto_timbangan_kg) == 8016 and float(t.total_tara_kg) == 16
        assert float(t.berat_barang_kg) == 8000
        a = await db.scalar(select(Audit).where(Audit.aksi == 'SIMPAN_TIMBANG_2'))
        assert json.loads(a.nilai_sesudah)['muatan_mandiri'] == 'karung'
    assert await final_count(c) == 1 and await count(c, Ticket) == 1
    detail = (await c.client.get(f'/timbangan/transaksi/{tid}')).text
    assert 'Integrasi PadiFlow tidak aktif' in detail
    assert 'Hubungkan ke barang keluar' not in detail

    # Koreksi karung tetap bisa dilakukan tanpa PadiFlow.
    kor = f'/timbangan/transaksi/{tid}/koreksi'
    f = fields((await c.client.get(kor)).text)
    r = await c.client.post(kor, data={**{k: v for k, v in f.items() if k.startswith('asli_')},
        'versi': f['versi'], 'alasan': 'Hitungan karung keliru', 'jumlah_karung': '300',
        'tara_per_karung_kg': '0,05'})
    assert 'Koreksi tersimpan' in r.text
    async with c.S() as db:
        t = await db.get(Ticket, tid)
        assert t.jumlah_karung == 300 and float(t.berat_barang_kg) == 8001


async def test_curah_selesai_tanpa_karung(ctx, tanpa_padiflow):
    c = ctx
    tid, _ = await first(c)
    await sakelar(c, False)
    _, r = await kirim(c, tid, muatan_curah='1')
    assert r.json()['tersimpan'], r.text
    async with c.S() as db:
        t = await db.get(Ticket, tid)
        assert t.selesai and not t.jumlah_karung and float(t.berat_barang_kg) == 8016


async def test_sementara_menyimpan_isian_petugas(ctx, tanpa_padiflow):
    c = ctx
    tid, _ = await first(c)
    await sakelar(c, False)
    key = str(uuid4())
    r = await c.client.post(f'/timbangan/tiket/{tid}', headers=headers(key), data=dict(
        kunci=key, berat_kg='11796', aksi='sementara', jumlah_karung='320', tara_per_karung_kg='0,05'))
    assert r.json()['tersimpan'], r.text
    f = fields((await c.client.get(f'/timbangan/tiket/{tid}')).text)
    assert f['jumlah_karung'] == '320' and f['tara_per_karung_kg'] == '0,05'
    async with c.S() as db:
        assert not (await db.get(Ticket, tid)).selesai


async def test_gangguan_padiflow_bukan_mode_mandiri(ctx, monkeypatch):
    """Saat integrasi aktif, ketikan petugas tidak pernah menggantikan sumber."""
    c = ctx
    tid, _ = await first(c)
    async def putus(*a, **k):
        raise klien_produksi.ProduksiTakTersedia('Fixture gangguan')
    monkeypatch.setattr(klien_produksi, '_minta', putus)
    assert 'name="isian_mandiri"' not in (await c.client.get(f'/timbangan/tiket/{tid}')).text
    # Formulir dibuka saat mandiri, lalu integrasi dinyalakan sebelum disimpan.
    _, r = await kirim(c, tid, jumlah_karung='320', tara_per_karung_kg='0,05')
    assert r.status_code == 422 and 'baru diaktifkan' in r.text
    async with c.S() as db:
        t = (await service.ambil_transaksi(db, tid)).trx
        akun = await db.get(TimbanganAkun, 1)
        with pytest.raises(service.LayananError, match='baru diaktifkan'):
            await service.simpan_timbang_kedua(db, akun=akun, kode=t.kode, berat_kg=11796,
                muatan=[service.InputMuatan(jenis_kode='PENGIRIMAN', jumlah_karung=320)],
                muatan_mandiri='karung')
    assert await final_count(c) == 0


async def test_pintu_perjalanan_pk_ikut_sakelar(ctx, monkeypatch):
    """Gerbang di klien, bukan hanya di pemanggil, menahan jalur PK."""
    monkeypatch.setattr(klien_produksi, 'terkonfigurasi', lambda: True)
    def terlarang(*a, **k):
        raise AssertionError('Tidak boleh membuka jaringan')
    monkeypatch.setattr(klien_produksi.httpx, 'AsyncClient', terlarang)
    await sakelar(ctx, False)
    for jalan in ('/internal/pk/pengiriman/1', '/internal/pk/pengiriman/1/sinkron/2'):
        with pytest.raises(klien_produksi.ProduksiDilarang, match='tidak diaktifkan'):
            await klien_produksi._minta('GET', jalan)
