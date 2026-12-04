"""Ukuran halaman nyata di SQL/HTTP; hanya database loopback uji_* existing."""
from urllib.parse import parse_qs, urlsplit
import json
import os
from pathlib import Path

from bs4 import BeautifulSoup
import httpx
import pytest
from sqlalchemy import event, insert, select, text

from app.timbangan import service
from app.timbangan.main import app
from app.timbangan.models import TimbanganTransaksi as T
from app.timbangan.routes import transaksi
from app.timbangan.security import NAMA_COOKIE, buat_token
from tests.pg.test_catatan_kosong import siapkan
from tests.pg.test_batas_laporan_pg import snapshot

pytestmark = pytest.mark.asyncio


async def siapkan_103(mesin, monkeypatch):
    data, today = await siapkan(mesin, monkeypatch)
    async with mesin() as db:
        row = dict((await db.execute(text('SELECT * FROM timbangan_transaksi WHERE id=2'))).mappings().one())
        row.pop('id')
        await db.execute(insert(T.__table__), [dict(row, kode=f'PAG-{i}', kunci_kiriman=None) for i in range(40)])
        await db.commit()
    return data, today


def tangkap(monkeypatch):
    hasil = []
    original = transaksi.render
    def render(request, name, **ctx):
        hasil.append(dict(total=ctx['total'], size=ctx['per_halaman'], page=ctx['halaman'],
                          ids=[b.trx.id for b in ctx['baris']], rows=ctx['baris']))
        return original(request, name, **ctx)
    monkeypatch.setattr(transaksi, 'render', render)
    return hasil


@pytest.mark.parametrize('role', [0, 1, 2])
async def test_ukuran_membatasi_sql_dan_relasi_halaman_saja(mesin, monkeypatch, role):
    data, _ = await siapkan_103(mesin, monkeypatch)
    captured = tangkap(monkeypatch)
    async with mesin() as db:
        expected = list((await db.scalars(select(T.id).order_by(T.tanggal.desc(), T.id.desc()))).all())
    before = await snapshot(mesin)
    calls, page_sql, writes, all_sql = [], [], [], []
    original = service.daftar_transaksi
    async def reader(db, f, **kwargs):
        rows = await original(db, f, **kwargs)
        calls.append((kwargs['batas'], kwargs['offset'], len(rows)))
        return rows
    monkeypatch.setattr(service, 'daftar_transaksi', reader)
    def sql(conn, cursor, statement, params, ctx, many):
        all_sql.append(statement)
        if statement.startswith(('INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'TRUNCATE')):writes.append(statement)
        if statement.startswith('SELECT timbangan_transaksi.id,') and 'coalesce(' in statement:
            assert 'LIMIT' in statement and 'OFFSET' in statement
            page_sql.append(tuple(params[-2:]))
    engine = mesin.kw['bind'].sync_engine
    event.listen(engine, 'before_cursor_execute', sql)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://uji',
            cookies={NAMA_COOKIE:buat_token(data['akun'][role].id)}) as c:
            counts = []
            for size in (10, 20, 50, 100):
                collected = []
                for page in range(1, (103 + size - 1)//size + 1):
                    all_sql.clear()
                    r = await c.get('/timbangan/transaksi', params={'per_halaman':size, 'hal':page})
                    assert r.status_code == 200 and r.headers['cache-control'] == 'private, no-store'
                    got = captured[-1]
                    assert got['total'] == 103 and got['size'] == size and got['page'] == page
                    assert got['ids'] == expected[(page-1)*size:page*size]
                    assert page_sql[-1] == (size, (page-1)*size)
                    collected += got['ids']
                    if page == 1:counts.append(len(all_sql))
                assert collected == expected and len(set(collected)) == 103
                r = await c.get('/timbangan/transaksi', params={'per_halaman':size,'hal':999})
                assert r.status_code == 200 and captured[-1]['ids'] == expected[((103-1)//size)*size:]
            # Lebih banyak kartu tidak menambah satu query per kartu.
            # Event engine fixture nyata; header middleware bernilai nol bila
            # penghitung runtime tidak dipasang pada engine fixture ini.
            assert all(n > 0 for n in counts) and len(set(counts)) == 1
            if os.environ.get('PHASE_OUT'):
                (Path(os.environ['PHASE_OUT'])/f'query-count-role-{role}.json').write_text(json.dumps(
                    dict(sizes=[10,20,50,100],query_counts=counts,role_index=role,fixture_rows=103))+'\n')
        assert all(size in (10,20,50,100) and n <= size for size,offset,n in calls)
        assert not writes
    finally:event.remove(engine, 'before_cursor_execute', sql)
    assert await snapshot(mesin) == before


@pytest.mark.parametrize('value', [None, '', '0', '-1', 'all', '1000', '20.0', 'abc', '100000000000000000000'])
async def test_ukuran_tidak_sah_kembali_20(mesin, monkeypatch, value):
    data, _ = await siapkan_103(mesin, monkeypatch)
    captured = tangkap(monkeypatch)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://uji',
        cookies={NAMA_COOKIE:buat_token(data['akun'][2].id)}) as c:
        r = await c.get('/timbangan/transaksi', params={} if value is None else {'per_halaman':value})
    assert r.status_code == 200 and captured[-1]['size'] == 20 and len(captured[-1]['ids']) == 20
    soup = BeautifulSoup(r.text, 'html.parser')
    assert [n['value'] for n in soup.select('#rh-per-halaman option')] == ['10','20','50','100']
    assert soup.select_one('#rh-per-halaman option[selected]')['value'] == '20'


@pytest.mark.parametrize('size', [10, 20, 50, 100])
async def test_batas_kosong_tepat_dan_lebih_satu(mesin, monkeypatch, size):
    data, _ = await siapkan_103(mesin, monkeypatch)
    captured = tangkap(monkeypatch)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://uji',
        cookies={NAMA_COOKIE:buat_token(data['akun'][2].id)}) as c:
        for n in (0, 1, size-1, size, size+1):
            # Mengatur data contoh sebelum GET; tidak memakai writer bisnis.
            async with mesin() as db:
                await db.execute(text("UPDATE timbangan_transaksi SET kode='OTHER-'||id"))
                await db.execute(text("UPDATE timbangan_transaksi SET kode='BOUND-'||id WHERE id<=:n"), {'n':n})
                await db.commit()
            r = await c.get('/timbangan/transaksi',params={'per_halaman':size,'cari':'BOUND-','hal':999})
            assert r.status_code == 200
            got = captured[-1]
            last = max(1, (n+size-1)//size)
            assert got['total'] == n and got['page'] == last
            assert len(got['ids']) == (n-(last-1)*size if n else 0)


async def test_filter_url_total_dan_aksi_tetap_native(mesin, monkeypatch):
    data, today = await siapkan_103(mesin, monkeypatch)
    captured = tangkap(monkeypatch)
    params = dict(per_halaman=10,hal=2,dari=today.isoformat(),sampai=today.isoformat(),
                  arah='MASUK',jenis='GABAH_BASAH',status='NORMAL',tiket='SELESAI',cari='PAG-')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://uji',
        cookies={NAMA_COOKIE:buat_token(data['akun'][2].id)}) as c:
        r = await c.get('/timbangan/transaksi',params=params)
    assert r.status_code == 200 and captured[-1]['total'] == 40 and len(captured[-1]['ids']) == 10
    soup = BeautifulSoup(r.text,'html.parser')
    nxt = parse_qs(urlsplit(soup.select_one('.rh-pagination a[rel=next]')['href']).query)
    assert nxt == {**{k:[str(v)] for k,v in params.items()},'hal':['3']}
    fields = {n['name']:n['value'] for n in soup.select('[data-rh-page-size] input')}
    assert 'hal' not in fields and fields == {k:str(v) for k,v in params.items() if k not in ('per_halaman','hal')}
    assert soup.select_one('form.rh-form input[name=per_halaman]')['value'] == '10'
    assert not soup.select('form.rh-form input[name=hal]')
    assert not soup.select('[data-baris-pilih]')  # Petugas tidak mendapat aksi SuperAdmin.
    for row in captured[-1]['rows']:
        assert service.boleh_membatalkan(data['akun'][2],row.trx) is False
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://uji') as c:
        denied = await c.get('/timbangan/transaksi?per_halaman=100')
    assert denied.status_code == 303 and '/masuk' in denied.headers['location']


async def test_ukuran_tidak_membuka_ruang_perusahaan_lain(mesin, monkeypatch):
    """Pola existing: deployment/DB berbeda, ID akun bertabrakan, token ditolak."""
    import json
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from app import database
    from app.database import Base
    from hmu_core import Perusahaan, ProdukAplikasiPerusahaan, Warehouse
    from hmu_identitas.ruang_data import KUNCI, pasang_pagar
    from tests.pg.test_batas_laporan_pg import isi

    a, today = await siapkan_103(mesin, monkeypatch)
    token_a = buat_token(a['akun'][2].id)
    url = mesin.kw['bind'].url
    assert url.host == '127.0.0.1' and url.database.startswith('uji_')
    name = url.database + '_peer'
    admin = create_async_engine(url, isolation_level='AUTOCOMMIT')
    peer = None; created = False
    try:
        async with admin.connect() as c:
            assert not await c.scalar(text('SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname=:n)'), {'n':name})
            await c.execute(text('CREATE DATABASE '+name));created=True
        peer = create_async_engine(url.set(database=name))
        async with peer.begin() as c:
            await c.run_sync(Base.metadata.create_all)
            await c.execute(text('CREATE TABLE setelan_pabrik(kunci VARCHAR(64) PRIMARY KEY,nilai TEXT NOT NULL)'))
        factory = async_sessionmaker(peer,expire_on_commit=False)
        b = await isi(factory,8)
        room = '00000000-0000-4000-8000-000000000032'
        async with factory() as db:
            await service.pastikan_jenis(db)
            db.add(Warehouse(nama_gudang='Gudang Sintetis B'))
            db.add(Perusahaan(id=32,kode='page-peer',nama='Perusahaan Sintetis B'))
            await db.flush()
            db.add(ProdukAplikasiPerusahaan(company_id=32,produk='teraflow',aktif=True,warisan=True))
            await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),
                {'k':KUNCI,'v':json.dumps(dict(company_id=32,ruang_id=room,sesi_lama_sampai=0))})
            await db.execute(text("UPDATE timbangan_transaksi SET tanggal=:d,kode='PEER-PRIVATE-'||id"),{'d':today})
            await db.commit()
        contexts=[]
        for cid,rid,factory,own,foreign in [
            (31,'00000000-0000-4000-8000-000000000031',mesin,a['akun'][2],None),
            (32,room,factory,b['akun'][2],token_a)]:
            with monkeypatch.context() as mp:
                mp.setenv('HMU_COMPANY_ID',str(cid));mp.setenv('HMU_RUANG_DATA',rid)
                mp.setattr(database,'SessionLocal',factory)
                pasang_pagar(factory.kw['bind'],wajib=True)
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://uji') as c:
                    good = await c.get('/timbangan/transaksi?per_halaman=100',cookies={NAMA_COOKIE:buat_token(own.id)})
                    assert good.status_code == 200
                    soup=BeautifulSoup(good.text,'html.parser')
                    contexts.append(soup.select_one('.rh-pagination')['data-rh-context'])
                    if cid==31:assert 'PEER-PRIVATE-' not in good.text
                    else:
                        bad = await c.get('/timbangan/transaksi?per_halaman=100',cookies={NAMA_COOKIE:foreign})
                        assert bad.status_code==303 and 'PEER-PRIVATE-' not in bad.text
        assert contexts[0]!=contexts[1]
    finally:
        if peer is not None:await peer.dispose()
        if created:
            async with admin.connect() as c:await c.execute(text('DROP DATABASE '+name))
        await admin.dispose()
