"""Hotfix: bacaan pertama tidak mensyaratkan perintah/siklus PadiFlow.

Memakai aplikasi dan fixture in-memory resmi yang sama dengan uji v2.
Tidak menguji atau mengaktifkan protokol baru.
"""
import re
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, func
from app.timbangan import service, siklus_pengiriman as cycle
from app.timbangan.models import TimbanganTransaksi, TimbanganAudit, TimbanganKiriman, TimbanganAkun, TimbanganSiklusPengiriman as Binding
from test_cycle_writer_v2 import ctx, first, fields, snapshot

pytestmark = pytest.mark.asyncio
PATH = '/timbangan/timbang/PENGIRIMAN'


def body(key):
    return dict(kunci=key, berat_kg='3780', nomor_polisi='B 123 UJ',
                nama_sopir='Sopir sintetis', cara_timbang='DUA_KALI')


def headers(key, account=1):
    return {'X-Timbangan-Kiriman':key, 'X-Timbangan-Akun':str(account)}


async def count(c, model):
    async with c.S() as db:
        return await db.scalar(select(func.count()).select_from(model))


@pytest.mark.parametrize('enabled', ['0', '1'])
async def test_first_without_order_is_independent_replay_safe_and_separate_per_intent(ctx, monkeypatch, enabled):
    c=ctx
    monkeypatch.setenv('TERAFLOW_SIKLUS_PENGIRIMAN_V2', enabled)
    async def forbidden(*args, **kwargs):
        raise AssertionError('First weighing must not call PadiFlow')
    monkeypatch.setattr(cycle, 'read_cycle', forbidden)
    monkeypatch.setattr(cycle, 'read_source', forbidden)
    monkeypatch.setattr(cycle, 'send_ack', forbidden)
    # Dua formulir dibuka sebelum salah satunya tersimpan. Detail sama sah
    # untuk dua niat berbeda; nomor yang diterbitkan tetap berbeda.
    forms=[fields((await c.client.get(PATH+'?mode=native')).text) for _ in range(2)]
    assert forms[0]['kunci'] != forms[1]['kunci']
    saved=[]
    for f in forms:
        key=f['kunci'];assert str(UUID(key))==key
        assert 'siklus_pengiriman_id' not in f and 'segel_siklus' not in f
        raw=body(key)
        response=await c.client.post(PATH, data=raw, headers=headers(key))
        assert response.status_code==200 and response.json()['tersimpan'], response.text
        result=response.json();saved.append(result)
        # Respons pertama boleh hilang. Kiriman yang sama mengembalikan
        # receipt kanonis, bukan memanggil penulis atau API peer lagi.
        for _ in range(2):
            retry=await c.client.post(PATH, data=raw, headers=headers(key))
            assert retry.json()==result
        conflict=await c.client.post(PATH, data={**raw,'berat_kg':'3790'}, headers=headers(key))
        assert conflict.status_code==409 and not conflict.json()['tersimpan']
    assert saved[0]['tujuan'] != saved[1]['tujuan']
    assert await count(c,TimbanganTransaksi)==2
    assert await count(c,TimbanganKiriman)==2
    assert await count(c,Binding)==0 and not c.sources and not c.acks
    async with c.S() as db:
        tickets=list((await db.scalars(select(TimbanganTransaksi))).all())
        assert len({t.kode for t in tickets})==2
        for t in tickets:
            assert t.arah=='KELUAR' and t.jenis_kode=='PENGIRIMAN'
            assert t.status_tiket=='TERBUKA' and not t.selesai
            assert float(t.timbang1_kg)==3780 and t.timbang2_kg is None
            assert t.berat_barang_kg is None and t.pelanggan_id is None
            assert t.timbang1_petugas_id==1 and t.kunci_kiriman in {f['kunci'] for f in forms}
        assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=='SIMPAN_TIMBANG_1'))==2


async def test_plain_html_and_legacy_operator_can_start_without_shared_actor(ctx):
    c=ctx
    await c.client.post('/timbangan/masuk', data=dict(username='legacy',sandi='fixture-pass',perangkat='UJI',tujuan=''))
    f=fields((await c.client.get(PATH+'?mode=native')).text);raw=body(f['kunci'])
    a=await c.client.post(PATH,data=raw,follow_redirects=False)
    b=await c.client.post(PATH,data=raw,follow_redirects=False)
    assert a.status_code==b.status_code==303
    assert a.headers['location']==b.headers['location']
    assert await count(c,TimbanganTransaksi)==1 and await count(c,Binding)==0
    async with c.S() as db:
        t=await db.scalar(select(TimbanganTransaksi))
        assert t.timbang1_petugas_id==2 and not t.selesai
        assert await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=='SIMPAN_TIMBANG_1'))==1


@pytest.mark.parametrize('mode', ['native','react'])
async def test_integrated_first_entry_preserves_both_shells_and_no_po_inputs(ctx, monkeypatch, mode):
    monkeypatch.setenv('TERAFLOW_REACT_PENGIRIMAN_UI','1')
    r=await ctx.client.get('/timbangan/pilih/KELUAR'+('?mode=native' if mode=='native' else ''))
    # /pilih has always redirected to the first route; use explicit Native
    # route to test the no-JS fallback as well as the ordinary React shell.
    r=await ctx.client.get(PATH+('?mode=native' if mode=='native' else ''))
    assert r.status_code==200 and 'Mulai dari pengiriman PadiFlow' not in r.text
    if mode=='native': assert 'data-simpan-luring' in r.text and fields(r.text)['kunci']
    else:
        assert r.headers['x-teraflow-frontend']=='react-pengiriman-ui-v1'
        data=await ctx.client.get('/timbangan/api/v1/pengiriman-ui/formulir')
        assert data.status_code==200, data.text
        assert 'siklus_pengiriman_id' not in data.json()['formulir']
        assert data.json()['formulir']['kunci']


@pytest.mark.parametrize('change', [{'berat_kg':'0'},{'berat_kg':'999999'},{'nomor_polisi':''},{'nama_sopir':''}])
async def test_invalid_first_still_rolls_back_ticket_receipt_and_audit(ctx, change):
    c=ctx;key=str(uuid4());before=await count(c,TimbanganAudit)
    r=await c.client.post(PATH,data={**body(key),**change},headers=headers(key))
    assert r.status_code==422 and not r.json()['tersimpan'],r.text
    assert await count(c,TimbanganTransaksi)==await count(c,TimbanganKiriman)==0
    assert await count(c,TimbanganAudit)==before


async def test_wrong_actor_receipt_and_existing_bound_key_do_not_gain_local_fallback(ctx):
    c=ctx;cid,tid,raw=await first(c);before=await snapshot(c,tid)
    # Strip source metadata from an already bound canonical key: reject it.
    r=await c.client.post(PATH,data=body(cid),headers=headers(cid))
    assert r.status_code==422 and 'siklus tertaut' in r.json()['pesan']
    assert await snapshot(c,tid)==before
    key=str(uuid4())
    wrong=await c.client.post(PATH,data=body(key),headers=headers(key,2))
    assert wrong.status_code==403 and await snapshot(c,tid)==before


async def test_first_independence_does_not_relax_unbound_second_finish_guard(ctx):
    c=ctx;key=str(uuid4())
    r=await c.client.post(PATH,data=body(key),headers=headers(key));assert r.json()['tersimpan']
    tid=int(re.search(r'/transaksi/(\d+)',r.json()['tujuan']).group(1))
    async with c.S() as db:
        t=await db.get(TimbanganTransaksi,tid);a=await db.get(TimbanganAkun,1)
        with pytest.raises(service.LayananError,match='identitas siklus terbukti'):
            await service.simpan_timbang_kedua(db,akun=a,kode=t.kode,berat_kg=13810)
        assert t.timbang2_kg is None and not t.selesai
    assert await count(c,TimbanganTransaksi)==1 and await count(c,Binding)==0


async def test_validation_redirect_retains_explicit_cycle_without_exposing_seal(ctx):
    from test_cycle_writer_v2 import envelope
    c=ctx;cid=str(uuid4());c.sources[cid]=envelope(cid)
    f=fields((await c.client.get(PATH+'?siklus_pengiriman_id='+cid)).text)
    raw={**body(f['kunci']), 'siklus_pengiriman_id':cid, 'segel_siklus':f['segel_siklus'], 'berat_kg':'0'}
    invalid=await c.client.post(PATH,data=raw,follow_redirects=False)
    assert invalid.status_code==303
    target=invalid.headers['location']
    assert 'siklus_pengiriman_id='+cid in target and 'segel_siklus' not in target
    again=await c.client.get(target)
    assert fields(again.text)['siklus_pengiriman_id']==cid and fields(again.text)['segel_siklus']
    # Incomplete legacy form cannot silently land on the new independent form.
    raw.pop('siklus_pengiriman_id')
    missing=await c.client.post(PATH,data=raw,follow_redirects=False)
    assert missing.status_code==303
    assert missing.headers['location'].startswith('/timbangan/tiket?err=')
    assert await count(c,TimbanganTransaksi)==0 and await count(c,Binding)==0


@pytest.mark.parametrize('path,extra', [
    (PATH, {'cara_timbang':'SEKALI'}),
    (PATH, {'cara_timbang':'PARTAI'}),
    ('/timbangan/partai/PENGIRIMAN/baru', {'aksi':'selesai','jumlah_karung':'1'}),
])
async def test_integrated_shipping_cannot_finish_through_once_or_partai(ctx, path, extra):
    c=ctx;key=str(uuid4());before=await count(c,TimbanganAudit)
    r=await c.client.post(path,data={**body(key),**extra},headers=headers(key))
    assert r.status_code==422 and not r.json()['tersimpan'],r.text
    assert 'dua kali timbang' in r.json()['pesan']
    assert await count(c,TimbanganTransaksi)==await count(c,TimbanganKiriman)==0
    assert await count(c,TimbanganAudit)==before
