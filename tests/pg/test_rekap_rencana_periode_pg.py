"""Typed period planning changes neither filters nor business reads."""
from dataclasses import asdict
from datetime import date

import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.dialects import postgresql

from app.timbangan import service
from app.timbangan.models import TimbanganTransaksi as T
from app.timbangan.security import NAMA_COOKIE, buat_token
from tests.pg.test_batas_laporan_pg import isi, snapshot, DARI, SAMPAI

pytestmark = pytest.mark.asyncio


def test_only_dates_are_literal_and_default_filter_is_unchanged():
    f = service.FilterTransaksi(dari=DARI, sampai=SAMPAI, cari="'; DROP TABLE secret; --")
    base = service._terapkan_filter(select(T.id), f).compile(dialect=postgresql.dialect())
    explicit = service._terapkan_filter(select(T.id), f, tanggal_literal=False).compile(dialect=postgresql.dialect())
    typed = service._terapkan_filter(select(T.id), f, tanggal_literal=True).compile(dialect=postgresql.dialect())
    assert str(base) == str(explicit) and base.params == explicit.params
    assert len(typed.literal_execute_params) == 2
    assert {p.value for p in typed.literal_execute_params} == {DARI, SAMPAI}
    assert all(type(p.value) is date for p in typed.literal_execute_params)
    assert f.cari not in str(typed)
    bad = service.FilterTransaksi(dari="2026-01-01'; DROP TABLE secret; --")
    compiled = service._terapkan_filter(select(T.id), bad, tanggal_literal=True).compile(dialect=postgresql.dialect())
    assert not compiled.literal_execute_params and bad.dari not in str(compiled)


@pytest.mark.parametrize('values', [
    {}, dict(dari=DARI, sampai=SAMPAI), dict(dari=SAMPAI, sampai=DARI),
    dict(dari=date(1999,1,1), sampai=date(1999,1,2)),
    dict(dari=DARI), dict(sampai=SAMPAI),
    dict(dari=DARI,sampai=SAMPAI,arah=('MASUK','RETUR_MASUK')),
    dict(dari=DARI,sampai=SAMPAI,status_kontrol=('NORMAL','PERLU_PEMERIKSAAN')),
    dict(dari=DARI,sampai=SAMPAI,status_tiket='TERBUKA'),
    dict(dari=DARI,sampai=SAMPAI,jenis_kode='GABAH_BASAH',sertakan_void=True),
    dict(dari=DARI,sampai=SAMPAI,cari='Pihak'),
    dict(dari=DARI,sampai=SAMPAI,nomor_polisi='W 123 UJ'),
])
async def test_all_summary_filters_and_nulls_match_native(mesin, values):
    await isi(mesin, 35)
    before = await snapshot(mesin)
    f = service.FilterTransaksi(**values)
    async with mesin() as db:
        a = asdict(await service.ringkasan_dashboard(db,f))
        b = asdict(await service.ringkasan_dashboard(db,f,tanggal_literal=True))
    assert a.keys() == b.keys()
    for key in a: assert b[key] == pytest.approx(a[key],rel=1e-12,abs=1e-6)
    assert await snapshot(mesin) == before


async def test_native_HTTP_periods_access_and_read_only(mesin, monkeypatch):
    from app.timbangan.main import app
    data = await isi(mesin, 35)
    before = await snapshot(mesin)
    original = service.ringkasan_dashboard
    async def old(db,f,**kwargs): return await original(db,f)
    writes=[]
    def watch(conn,cursor,sql,params,ctx,many):
        if sql.lstrip().upper().startswith(('INSERT','UPDATE','DELETE','ALTER','CREATE','DROP')):writes.append(sql)
    engine=mesin.kw['bind'].sync_engine
    event.listen(engine,'before_cursor_execute',watch)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://uji') as client:
            for i,role in enumerate(('admin','superadmin','operator')):
                client.cookies.set(NAMA_COOKIE,buat_token(data['akun'][i].id))
                for query in ('','?dari=bad','?dari=1999-01-01&sampai=1999-01-02',
                              f'?dari={DARI}&sampai={SAMPAI}',f'?dari={SAMPAI}&sampai={DARI}'):
                    monkeypatch.setattr(service,'ringkasan_dashboard',old)
                    a=await client.get('/timbangan/laporan'+query)
                    monkeypatch.setattr(service,'ringkasan_dashboard',original)
                    b=await client.get('/timbangan/laporan'+query)
                    assert a.status_code == b.status_code == (403 if role=='operator' else 200)
                    assert a.content == b.content
            client.cookies.clear()
            assert (await client.get('/timbangan/laporan')).status_code == 303
        assert not writes
        assert await snapshot(mesin) == before
    finally:
        event.remove(engine,'before_cursor_execute',watch)
        monkeypatch.setattr(service,'ringkasan_dashboard',original)
