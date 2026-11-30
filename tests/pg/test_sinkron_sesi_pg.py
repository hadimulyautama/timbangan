"""Sesi dicabut/kedaluwarsa tetap ditolak sebelum pengiriman native."""
from uuid import uuid4
import pytest
from app.timbangan.models import TimbanganAkun
from app.timbangan.security import NAMA_COOKIE,buat_token
from tests.pg.test_batas_laporan_pg import isi,snapshot

pytestmark=pytest.mark.asyncio

@pytest.mark.parametrize('case',['kedaluwarsa','nonaktif','versi_naik'])
async def test_sesi_sinkron_dan_POST_tetap_menolak_token_tidak_sah(mesin,klien,case):
    fixture=await isi(mesin,30);aid=fixture['akun'][2].id;token=buat_token(aid)
    assert (await klien.get('/timbangan/kiriman/sesi',headers={'Cookie':NAMA_COOKIE+'='+token})).json()=={'akun_id':aid}
    if case=='kedaluwarsa':token=buat_token(aid,hari=-1)
    else:
        async with mesin() as db:
            actor=await db.get(TimbanganAkun,aid)
            if case=='nonaktif':actor.status='nonaktif'
            else:actor.token_version+=1
            await db.commit()
    before=await snapshot(mesin);cookie={'Cookie':NAMA_COOKIE+'='+token}
    assert (await klien.get('/timbangan/kiriman/sesi',headers=cookie,follow_redirects=False)).status_code==303
    key=str(uuid4());headers={**cookie,'X-Timbangan-Kiriman':key,'X-Timbangan-Akun':str(aid)}
    response=await klien.post('/timbangan/timbang/GABAH_BASAH',headers=headers,data={'kunci':key,'berat_kg':'15000'},follow_redirects=False)
    assert response.status_code==401 and not response.json()['tersimpan']
    assert await snapshot(mesin)==before
