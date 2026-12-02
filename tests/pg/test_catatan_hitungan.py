"""Batas periode dan masukan pengguna tetap sama pada hitungan Catatan."""
from datetime import date, timedelta

import pytest
from sqlalchemy import event, text

from app.timbangan import service
from tests.pg.test_catatan_kosong import siapkan

pytestmark = pytest.mark.asyncio


async def test_batas_tanggal_inklusif_void_dan_periode_terbalik(mesin, monkeypatch):
    _, today = await siapkan(mesin, monkeypatch)
    async with mesin() as db:
        for tid, day in [(1, today-timedelta(days=13)), (2, today-timedelta(days=14)),
                         (3, today), (4, today+timedelta(days=1)),
                         (5, today-timedelta(days=365)), (6, date.min), (7, date.max)]:
            await db.execute(text('UPDATE timbangan_transaksi SET tanggal=:day WHERE id=:id'), {'day': day, 'id': tid})
        await db.commit()
    for start, end in [(today-timedelta(days=13), today), (today-timedelta(days=365), today),
                       (today, today), (today, today-timedelta(days=1)), (date.min, date.max)]:
        for void in (False, True):
            for status in (None, 'NORMAL', 'PERLU_PEMERIKSAAN'):
                async with mesin() as db:
                    sql = '''SELECT count(id) FROM timbangan_transaksi
                        WHERE tanggal>=:a AND tanggal<=:b AND (:void OR status_transaksi='AKTIF')'''
                    params = {'a': start, 'b': end, 'void': void}
                    if status:
                        sql += ' AND status_kontrol=:status'
                        params['status'] = status
                    expected = await db.scalar(text(sql), params)
                    actual = await service.hitung_transaksi(db, service.FilterTransaksi(
                        dari=start, sampai=end, sertakan_void=void, status_kontrol=status))
                    assert actual == expected, (start, end, void, status, actual, expected)


async def test_literal_hanya_tanggal_pencarian_tetap_parameter(mesin, monkeypatch):
    _, today = await siapkan(mesin, monkeypatch)
    cari = "Teks' OR 1=1; --"
    async with mesin() as db:
        await db.execute(text('UPDATE timbangan_transaksi SET pihak_nama=:nama WHERE id=2'), {'nama': cari})
        await db.commit()
    captured = []
    def capture(conn, cursor, statement, params, context, many):
        if statement.startswith('SELECT count(timbangan_transaksi.id)'):
            captured.append((statement, params))
    event.listen(mesin.kw['bind'].sync_engine, 'before_cursor_execute', capture)
    try:
        async with mesin() as db:
            actual = await service.hitung_transaksi(db, service.FilterTransaksi(
                dari=today-timedelta(days=13), sampai=today, sertakan_void=True, cari=cari,
                status_kontrol='NORMAL'))
    finally:
        event.remove(mesin.kw['bind'].sync_engine, 'before_cursor_execute', capture)
    assert actual == 1 and len(captured) == 1
    sql, params = captured[0]
    assert str(today) in sql and str(today-timedelta(days=13)) in sql
    assert cari not in sql and any(cari in str(p) for p in params)


async def test_tanpa_status_tetap_memakai_parameter_tanggal_native(mesin, monkeypatch):
    _, today = await siapkan(mesin, monkeypatch)
    captured = []
    def capture(conn, cursor, statement, params, context, many):
        if statement.startswith('SELECT count(timbangan_transaksi.id)'):
            captured.append((statement, params))
    event.listen(mesin.kw['bind'].sync_engine, 'before_cursor_execute', capture)
    try:
        async with mesin() as db:
            assert await service.hitung_transaksi(db, service.FilterTransaksi(
                dari=today-timedelta(days=13), sampai=today, sertakan_void=True)) == 63
    finally:
        event.remove(mesin.kw['bind'].sync_engine, 'before_cursor_execute', capture)
    assert len(captured) == 1
    sql, params = captured[0]
    assert str(today) not in sql and today in params
