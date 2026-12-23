"""Delta standar daftar, hanya fixture memori dan pembaca lokal existing."""
import json
import pytest
from sqlalchemy import event
from test_web import app_uji,klien
from test_audit_react import super_login,count
from app import database
from app.timbangan.db import sekarang
from app.timbangan.models import TimbanganAudit
from app.timbangan.audit_ui.business.paging import size,page
from bs4 import BeautifulSoup

@pytest.mark.parametrize('limit',[10,20,50,100])
@pytest.mark.parametrize('boundary',['empty','below','exact','above'])
async def test_audit_server_boundaries_stable_ids_and_native_paging(klien,app_uji,limit,boundary):
    await super_login(klien,app_uji)
    n={'empty':0,'below':limit-1,'exact':limit,'above':limit+1}[boundary]
    async with database.SessionLocal() as db:
        stamp=sekarang()
        for i in range(n):db.add(TimbanganAudit(waktu=stamp,aksi='KOREKSI',entitas='transaksi',entitas_id=str(i),ringkasan='SIZE SYNTH'))
        await db.commit()
    before=await count();url=f'/timbangan/api/v1/audit?per_halaman={limit}&cari=SIZE+SYNTH'
    r=await klien.get(url);assert r.status_code==200
    body=r.json();assert body['total']==n and body['per_halaman']==limit and len(body['baris'])==min(limit,n)
    ids=[row['id'] for row in body['baris']];assert ids==sorted(ids,reverse=True)
    last=(await klien.get(url+'&hal=999')).json()
    assert last['halaman']==max(1,(n+limit-1)//limit) and last['berikutnya'] is None
    if boundary=='above':assert len(last['baris'])==1 and not set(ids)&{row['id'] for row in last['baris']}
    native=await klien.get(f'/timbangan/audit?per_halaman={limit}&cari=SIZE+SYNTH&mode=native');dom=BeautifulSoup(native.text,'html.parser')
    assert [int(o['value']) for o in dom.select('[aria-label="Jumlah data per halaman"] option')]==[10,20,50,100]
    assert len(dom.select('tbody tr'))==min(limit,n)
    if not n:assert '0 data' in dom.get_text() and '1–0' not in dom.get_text()
    if body['berikutnya']:assert 'per_halaman='+str(limit) in body['berikutnya']
    assert await count()==before

async def test_audit_invalid_sizes_default_twenty_and_limit_reaches_sql(klien,app_uji):
    await super_login(klien,app_uji)
    for invalid in ['', '0','-1','999','all','1e3']:
        assert (await klien.get('/timbangan/api/v1/audit?per_halaman='+invalid)).json()['per_halaman']==20
    calls=[]
    async with database.SessionLocal() as db:engine=db.bind.sync_engine
    def trace(conn,cursor,statement,parameters,context,executemany):
        if 'FROM timbangan_audit' in statement and 'LIMIT' in statement:calls.append((statement,parameters))
    event.listen(engine,'before_cursor_execute',trace)
    try:r=await klien.get('/timbangan/api/v1/audit?per_halaman=100')
    finally:event.remove(engine,'before_cursor_execute',trace)
    assert r.status_code==200 and len(calls)==1 and tuple(calls[0][1])[-2:]==(100,0)

def test_audit_paging_is_pure_and_bounded():
    assert [size(str(n)) for n in (10,20,50,100)]==[10,20,50,100]
    assert size(None)==size('999')==20 and page('bad')==page('-1')==page(str(2**64))==1
