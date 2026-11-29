"""Satu label baca hasil tersimpan; tidak mengubah kontrak angka apa pun."""
from decimal import Decimal
import json,hashlib
import pytest
from bs4 import BeautifulSoup
from sqlalchemy import select
from test_web import app_uji,klien,login
from test_rincian_keluar import buat_tiket
from app import database
from app.timbangan.models import TimbanganTransaksi


async def sidik():
    # Seluruh tabel fixture, bukan hanya hitungan audit atau nilai kartu.
    async with database.SessionLocal() as db:
        conn=await db.connection()
        assert conn.engine.url.drivername=='sqlite+aiosqlite'
        names=(await conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")).scalars().all()
        rows=[]
        for name in names:
            assert name.replace('_','').isalnum()
            data=(await conn.exec_driver_sql('SELECT * FROM "'+name+'"')).all()
            rows.append((name,sorted([tuple(str(x) for x in row) for row in data])))
        return hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest()


@pytest.mark.parametrize('raw,label',[
    ('0','0,00 kg'),('0.004','0,00 kg'),('0.005','0,00 kg'),
    ('0.009','0,00 kg'),('0.01','0,01 kg'),('501.25','501,25 kg'),
    ('9800.50','9.800,50 kg'),('-0.009','-0,00 kg'),('-1.25','-1,25 kg'),
    ('0.015','0,02 kg'),('-0.015','-0,02 kg'),
])
async def test_label_berat_hasil_keluar_dua_desimal_tanpa_mutasi(klien,raw,label):
    tid=await buat_tiket()
    async with database.SessionLocal() as db:
        trx=await db.get(TimbanganTransaksi,tid)
        # Nilai sintetis/historis untuk membaca, bukan perubahan aturan input.
        trx.berat_barang_kg=Decimal(raw);await db.commit()
    await login(klien,'budi')
    before=await sidik()
    response=await klien.get(f'/timbangan/transaksi/{tid}')
    assert response.status_code==200
    soup=BeautifulSoup(response.text,'html.parser')
    assert soup.select_one('.rd-weight strong').get_text(strip=True)==label
    async with database.SessionLocal() as db:
        trx=await db.get(TimbanganTransaksi,tid)
        assert Decimal(str(trx.berat_barang_kg))==Decimal(raw)
    assert await sidik()==before


@pytest.mark.parametrize('state',['TERBUKA','VOID'])
async def test_label_bukan_hasil_final_tetap_belum_tersedia(klien,state):
    tid=await buat_tiket(selesai=state=='VOID')
    if state=='VOID':
        async with database.SessionLocal() as db:
            trx=await db.get(TimbanganTransaksi,tid)
            trx.status_transaksi='VOID';trx.void_alasan='Fixture';await db.commit()
    await login(klien,'budi');before=await sidik()
    response=await klien.get(f'/timbangan/transaksi/{tid}')
    assert BeautifulSoup(response.text,'html.parser').select_one('.rd-weight strong').get_text(strip=True)=='Hasil akhir belum tersedia'
    assert await sidik()==before
