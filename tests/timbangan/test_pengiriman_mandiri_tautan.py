"""Delta P1 pada entry HTTP Tera; provider port mengikuti kontrak PF #193.

Bukan bukti runtime dua aplikasi. Reader muatan/verifier PF tetap owner PF;
fixture port menolak unlinked/unloaded dan tidak mengubah stok.
"""
import copy
from dataclasses import replace
from uuid import uuid4
from unittest.mock import AsyncMock
import pytest
from sqlalchemy import select,func
from app.timbangan import service,pengiriman_mandiri as local,klien_produksi,logic
from app.timbangan.models import TimbanganTransaksi as Ticket,TimbanganAudit as Audit,TimbanganKiriman as Receipt,TimbanganAkun
from test_cycle_writer_v2 import ctx,fields,envelope
from test_pengiriman_pertama_mandiri import PATH,body,headers,count

pytestmark=pytest.mark.asyncio


def source():
    s=envelope(str(uuid4()))['sumber'];s.pop('siklus_id');s.pop('versi_sumber')
    return s


async def first(c):
    f=fields((await c.client.get(PATH+'?mode=native')).text);raw=body(f['kunci'])
    r=await c.client.post(PATH,data=raw,headers=headers(raw['kunci']))
    assert r.json()['tersimpan'],r.text
    async with c.S() as db:t=await db.scalar(select(Ticket).where(Ticket.kunci_kiriman==raw['kunci']));tid=t.id
    return tid,raw


async def final_count(c):
    async with c.S() as db:return await db.scalar(select(func.count()).select_from(Audit).where(Audit.aksi=='SIMPAN_TIMBANG_2'))


async def test_first_then_explicit_link_second_and_lost_ack_keep_one_ticket(ctx,monkeypatch):
    c=ctx;tid,initial=await first(c);calls=[];state=dict(linked=False,loaded=False)
    s=source()
    async def read(requested):
        calls.append(requested);assert requested==tid
        if not state['linked']:raise klien_produksi.ProduksiTakTersedia('Tiket belum tertaut secara eksplisit.')
        if not state['loaded']:raise klien_produksi.ProduksiTakTersedia('Muatan belum dinyatakan selesai.')
        return copy.deepcopy(s)
    verify=AsyncMock(return_value={'selesai':True,'catatan':'Fixture kontrak saja'})
    monkeypatch.setattr(klien_produksi,'muatan_pengiriman',read)
    monkeypatch.setattr(klien_produksi,'selesaikan_pengiriman',verify)
    key=str(uuid4());raw=dict(kunci=key,berat_kg='11796',aksi='selesai')
    for linked,loaded in [(False,False),(True,False)]:
        state.update(linked=linked,loaded=loaded)
        rejected=await c.client.post(f'/timbangan/tiket/{tid}',data=raw,headers=headers(key))
        assert rejected.status_code==422 and not rejected.json()['tersimpan'],rejected.text
        assert await count(c,Ticket)==1 and await final_count(c)==0
    state['loaded']=True
    r=await c.client.post(f'/timbangan/tiket/{tid}',data=raw,headers=headers(key))
    assert r.status_code==200 and r.json()['tersimpan'],r.text
    n=len(calls)
    retry=await c.client.post(f'/timbangan/tiket/{tid}',data=raw,headers=headers(key))
    assert retry.json()==r.json() and len(calls)==n
    assert verify.await_count==1
    assert verify.await_args.args==(tid,31)
    assert verify.await_args.kwargs=={'sidik_sumber':'a'*64}
    async with c.S() as db:
        t=await db.get(Ticket,tid)
        assert t.selesai and t.kunci_kiriman==initial['kunci'] and float(t.timbang1_kg)==3780
        assert float(t.timbang2_kg)==11796 and float(t.netto_timbangan_kg)==8016
        assert float(t.total_tara_kg)==16 and float(t.berat_barang_kg)==float(t.berat_acuan_kg)==8000
        assert float(t.selisih_kg)==0 and t.pengiriman_snapshot['penerima']==s['penerima']
        assert await local.asal_terbukti(db,t)
    assert await count(c,Ticket)==1 and await final_count(c)==1
    assert await count(c,Receipt)==2  # first and second, not a new ticket


@pytest.mark.parametrize('bad', ['dictionary','wrong-ticket','wrong-key','wrong-company','wrong-room','wrong-actor','expired','source-changed','ticket-changed'])
async def test_attachment_proof_is_internal_and_pinned_before_native_write(ctx,monkeypatch,bad):
    c=ctx;tid,_=await first(c)
    monkeypatch.setattr(klien_produksi,'muatan_pengiriman',AsyncMock(return_value=source()))
    async with c.S() as db:
        t=(await service.ambil_transaksi(db,tid)).trx;a=await db.get(TimbanganAkun,1)
        data,proof=await local.baca(db,a,t)
        if bad=='dictionary':proof=proof.__dict__
        elif bad=='wrong-ticket':proof=replace(proof,tiket_id=tid+1)
        elif bad=='wrong-key':proof=replace(proof,kunci=str(uuid4()))
        elif bad=='wrong-company':proof=replace(proof,company_id=142)
        elif bad=='wrong-room':proof=replace(proof,ruang_id=str(uuid4()))
        elif bad=='wrong-actor':proof=replace(proof,aktor=())
        elif bad=='expired':proof=replace(proof,dibuat=proof.dibuat-91)
        elif bad=='source-changed':data['muatan'][0]['berat_kg']='9000'
        elif bad=='ticket-changed':t.jumlah_revisi=1;await db.flush()
        with pytest.raises(service.LayananError):
            await service.simpan_timbang_kedua(db,akun=a,kode=t.kode,berat_kg=11796,
                pengiriman_snapshot=data,bukti_tautan_mandiri=proof)
        await db.rollback()
        t=await db.get(Ticket,tid);assert t.timbang2_kg is None and not t.selesai
    assert await count(c,Ticket)==1 and await final_count(c)==0


@pytest.mark.parametrize('bad',['missing-fingerprint','missing-owner','wrong-owner','v2-source','duplicate-item'])
async def test_legacy_attachment_requires_complete_canonical_source(ctx,monkeypatch,bad):
    c=ctx;tid,_=await first(c);s=source()
    if bad=='missing-fingerprint':s['sidik_sumber']=None
    elif bad=='missing-owner':s['penerima']=[]
    elif bad=='wrong-owner':s['muatan'][0]['pelanggan_id']=72
    elif bad=='v2-source':s.update(siklus_id=str(uuid4()),versi_sumber=1)
    elif bad=='duplicate-item':s['muatan'].append(copy.deepcopy(s['muatan'][0]))
    monkeypatch.setattr(klien_produksi,'muatan_pengiriman',AsyncMock(return_value=s))
    async with c.S() as db:
        t=(await service.ambil_transaksi(db,tid)).trx;a=await db.get(TimbanganAkun,1)
        with pytest.raises(service.LayananError):await local.baca(db,a,t)
    assert await final_count(c)==0


async def test_historical_unmarked_ticket_cannot_be_adopted_from_source_payload(ctx,monkeypatch):
    c=ctx
    async with c.S() as db:
        a=await db.get(TimbanganAkun,1)
        t=await service._simpan_timbang_pertama_native(db,akun=a,data=service.InputTimbang(
            kunci=str(uuid4()),arah=logic.KELUAR,jenis_kode='PENGIRIMAN',berat_kg=3780,
            nomor_polisi='B 123 UJ',nama_sopir='Sopir sintetis'))
        reader=AsyncMock(return_value=source());monkeypatch.setattr(klien_produksi,'muatan_pengiriman',reader)
        with pytest.raises(service.LayananError,match='identitas siklus terbukti'):await local.baca(db,a,t)
        reader.assert_not_awaited()
    assert await count(c,Ticket)==1 and await final_count(c)==0


async def test_raw_second_outage_then_source_recovery_and_lost_verifier_ack(ctx,monkeypatch):
    c=ctx;tid,initial=await first(c);unavailable=AsyncMock(side_effect=klien_produksi.ProduksiTakTersedia('Fixture outage'))
    monkeypatch.setattr(klien_produksi,'muatan_pengiriman',unavailable)
    # Existing Simpan sementara keeps raw only, without an API dependency.
    draft_key=str(uuid4())
    draft=await c.client.post(f'/timbangan/tiket/{tid}',data=dict(kunci=draft_key,berat_kg='11796',aksi='sementara'),headers=headers(draft_key))
    assert draft.json()['tersimpan'],draft.text
    unavailable.assert_not_awaited()
    async with c.S() as db:
        t=await db.get(Ticket,tid);assert not t.selesai and float(t.timbang2_kg)==11796
        assert t.berat_barang_kg is None and t.pengiriman_snapshot is None
    monkeypatch.setattr(klien_produksi,'muatan_pengiriman',AsyncMock(return_value=source()))
    lost=AsyncMock(side_effect=klien_produksi.ProduksiTakTersedia('Fixture ACK lost after verifier'))
    monkeypatch.setattr(klien_produksi,'selesaikan_pengiriman',lost)
    key=str(uuid4());raw=dict(kunci=key,berat_kg='11796',aksi='selesai')
    final=await c.client.post(f'/timbangan/tiket/{tid}',data=raw,headers=headers(key))
    assert final.json()['tersimpan'] and final.json()['peringatan'],final.text
    replay=await c.client.post(f'/timbangan/tiket/{tid}',data=raw,headers=headers(key))
    assert replay.json()==final.json() and lost.await_count==1
    async with c.S() as db:
        t=await db.get(Ticket,tid);assert t.selesai and t.kunci_kiriman==initial['kunci']
        assert float(t.timbang1_kg)==3780 and float(t.timbang2_kg)==11796 and float(t.berat_barang_kg)==8000
    assert await count(c,Ticket)==1
    assert await final_count(c)==1
