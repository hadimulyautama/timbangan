"""Ekspor identik tanpa membaca blob/relasi; pembaca layar tetap lengkap."""
import csv,io
import pytest
from sqlalchemy import event
from app.timbangan import service
from app.timbangan.security import NAMA_COOKIE,buat_token
from tests.pg.test_batas_laporan_pg import isi,DARI,SAMPAI,snapshot
pytestmark=pytest.mark.asyncio

async def test_csv_identik_tanpa_relasi_dan_pembaca_layar_tetap_lengkap(mesin,klien,monkeypatch):
    data=await isi(mesin,30);before=await snapshot(mesin)
    sql=[];engine=mesin.kw['bind'].sync_engine
    def query(conn,cursor,statement,*args):sql.append(statement)
    event.listen(engine,'before_cursor_execute',query)
    headers={'Cookie':NAMA_COOKIE+'='+buat_token(data['akun'][0].id)}
    path=f'/timbangan/ekspor.csv?dari={DARI}&sampai={SAMPAI}'
    try:r=await klien.get(path,headers=headers)
    finally:event.remove(engine,'before_cursor_execute',query)
    assert r.status_code==200
    rows=list(csv.DictReader(io.StringIO(r.text)));assert len(rows)==30 and len(rows[0])==21
    for table in ['timbangan_foto','timbangan_muatan','timbangan_penimbangan','timbangan_kendaraan']:
        assert not any('FROM '+table+' ' in s.replace('\n',' ') for s in sql),table
    # Pembanding memakai jalur lengkap native, bukan menulis ulang formatter.
    asli=service.daftar_transaksi
    async def lengkap(db,f,*,batas=100,offset=0,muat_relasi=True):
        return await asli(db,f,batas=batas,offset=offset,muat_relasi=True)
    with monkeypatch.context() as m:
        m.setattr(service,'daftar_transaksi',lengkap)
        lama=await klien.get(path,headers=headers)
    assert lama.status_code==200 and lama.content==r.content
    assert lama.headers['content-disposition']==r.headers['content-disposition']
    async with mesin() as db:
        baris=await service.daftar_transaksi(db,service.FilterTransaksi(dari=DARI,sampai=SAMPAI))
        foto=next(b.trx for b in baris if b.trx.kode=='UJB-000007').foto
        assert len(foto)==1 and foto[0].nama_file=='sintetis.jpg'
        # Konten memang deferred pada model native; akses byte perlu await.
        await db.refresh(foto[0],attribute_names=['konten'])
        assert foto[0].konten==b'FOTO-SINTETIS'*1024
    staff={'Cookie':NAMA_COOKIE+'='+buat_token(data['akun'][2].id)}
    assert (await klien.get(path,headers=staff)).status_code==403
    assert await snapshot(mesin)==before
