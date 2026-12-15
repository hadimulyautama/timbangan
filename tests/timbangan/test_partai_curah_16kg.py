"""Partai curah keluar memakai kg; karung tetap wajib pada kemasan."""
import json,re,socket
from uuid import uuid4
from urllib.parse import parse_qs,urlsplit
import pytest
from sqlalchemy import text,select,func
from app import database
from app.timbangan.models import TimbanganTransaksi,TimbanganPenimbangan,TimbanganKiriman
from hmu_core.proses_db import ArusProsesTerpadu
from test_web import app_uji,klien,login

KODE='hs_1234567890abcde'

@pytest.fixture(autouse=True)
def no_external_network(monkeypatch):
    def deny(*args,**kw):raise AssertionError('No external network allowed in fixture')
    monkeypatch.setattr(socket.socket,'connect',deny)

async def master(form='curah'):
    async with database.SessionLocal() as db:
        await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),
            dict(k='jenis_hasil_samping:'+KODE,v=json.dumps(dict(kode=KODE,nama='Curah hanya nama',aktif=True,bentuk=form,kg_karung=50 if form=='karung' else None))))
        await db.commit()

async def state():
    async with database.SessionLocal() as db:
        rows=list((await db.scalars(select(TimbanganTransaksi))).all())
        return [(r.id,r.status_tiket,float(r.timbang1_kg),float(r.berat_barang_kg or 0)) for r in rows],await db.scalar(select(func.count()).select_from(TimbanganPenimbangan)),await db.scalar(select(func.count()).select_from(ArusProsesTerpadu))

@pytest.mark.parametrize('continuing',[False,True])
async def test_16kg_curah_tanpa_karung_awal_lanjut_dan_replay(klien,continuing):
    await master();await login(klien)
    path='/timbangan/partai/'+KODE.upper()+'/baru'
    f=await klien.get(path);assert f.status_code==200
    assert 'name="jumlah_karung"' not in f.text
    k=re.search(r'name="kunci" value="([0-9a-f-]{36})"',f.text).group(1)
    body=dict(kunci=k,supplier_id='1',berat_kg='16',aksi='sementara' if continuing else 'selesai')
    if continuing:
        r=await klien.post(path,data=body,follow_redirects=False);assert r.status_code==303
        rows,steps,stock=await state();assert len(rows)==1 and rows[0][1:3]==('TERBUKA',16)
        path='/timbangan/partai/'+str(rows[0][0]);f=await klien.get(path)
        assert 'name="jumlah_karung"' not in f.text
        body=dict(kunci=str(uuid4()),aksi='selesai')
    headers={'x-timbangan-kiriman':body['kunci'],'x-timbangan-akun':'1'}
    r=await klien.post(path,data=body,headers=headers,follow_redirects=False)
    assert r.status_code==200 and r.json()['tersimpan'],r.text
    rows,steps,stock=await state();assert len(rows)==1 and rows[0][1:]==('SELESAI',16,16) and steps==1 and stock==0
    replay=await klien.post(path,data=body,headers=headers,follow_redirects=False)
    assert replay.status_code==200 and replay.json()==r.json()
    assert await state()==(rows,steps,stock)
    changed=await klien.post(path,data={**body,'berat_kg':'17'},headers=headers,follow_redirects=False)
    assert changed.status_code==409 and await state()==(rows,steps,stock)

@pytest.mark.parametrize('continuing',[False,True])
async def test_produk_karung_masih_wajib_meski_namanya_curah(klien,continuing):
    await master('karung');await login(klien)
    path='/timbangan/partai/'+KODE.upper()+'/baru'
    f=await klien.get(path);assert 'name="jumlah_karung"' in f.text
    body=dict(kunci=str(uuid4()),supplier_id='1',berat_kg='16',aksi='sementara' if continuing else 'selesai')
    if continuing:
        r=await klien.post(path,data=body,follow_redirects=False);assert r.status_code==303
        rows,_,_=await state();path='/timbangan/partai/'+str(rows[0][0]);f=await klien.get(path)
        assert 'name="jumlah_karung"' in f.text
        body=dict(kunci=str(uuid4()),aksi='selesai')
    r=await klien.post(path,data=body,follow_redirects=False)
    assert r.status_code==303 and 'Jumlah karung belum diisi' in parse_qs(urlsplit(r.headers['location']).query)['err'][0]
    rows,_,stock=await state();assert stock==0
    assert rows[0][1]=='TERBUKA' if continuing else rows==[]
