"""Independent first weighing; retain guards for explicit cycles and old drafts."""
import re
from uuid import uuid4
import pytest
from sqlalchemy import select, func
from app.timbangan.models import TimbanganTransaksi, TimbanganSiklusPengiriman as Binding
from test_cycle_writer_v2 import ctx, first, fields, snapshot, envelope

pytestmark=pytest.mark.asyncio

async def test_no_cycle_entry_opens_local_form_without_creating_or_resolving_cycle(ctx):
 c=ctx
 response=await c.client.get('/timbangan/timbang/PENGIRIMAN')
 assert response.status_code==200
 assert 'Mulai dari pengiriman PadiFlow' not in response.text
 assert 'Identitas/kunci siklus tidak sah.' not in response.text
 assert 'data-simpan-luring' in response.text
 assert fields(response.text)['kunci']
 assert 'segel_siklus' not in fields(response.text)
 async with c.S()as db:
  assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==0
  assert await db.scalar(select(func.count()).select_from(Binding))==0

async def test_existing_cycle_and_invalid_scope_keep_same_guards(ctx):
 c=ctx;cid,tid,_=await first(c);before=await snapshot(c,tid)
 bare=await c.client.get('/timbangan/timbang/PENGIRIMAN')
 assert 'data-simpan-luring' in bare.text and 'Mulai dari pengiriman PadiFlow' not in bare.text
 same=await c.client.get('/timbangan/timbang/PENGIRIMAN',params={'siklus_pengiriman_id':cid})
 assert f'/timbangan/tiket/{tid}' in str(same.url)
 bad=await c.client.get('/timbangan/timbang/PENGIRIMAN',params={'siklus_pengiriman_id':'legacy-invalid'})
 assert 'Identitas/kunci siklus tidak sah.' in bad.text
 other=str(uuid4());c.sources[other]=envelope(other);c.sources[other]['company_id']=142
 foreign=await c.client.get('/timbangan/timbang/PENGIRIMAN',params={'siklus_pengiriman_id':other})
 assert 'Perusahaan atau kontrak sumber berubah.' in foreign.text
 assert await snapshot(c,tid)==before

async def test_old_draft_invalid_key_is_not_rotated_and_timeout_replays_same_cycle(ctx):
 c=ctx;cid,tid,_=await first(c);path=f'/timbangan/tiket/{tid}'
 f=fields((await c.client.get(path+'?mode=native')).text)
 raw=dict(kunci=f['kunci'],berat_kg='13810',waktu=f['waktu'],aksi='selesai')
 preview=await c.client.post(path+'/pratinjau',data=raw);assert preview.status_code==200
 raw['cycle_proof']=preview.json()['cycle_proof'];before=await snapshot(c,tid)
 for invalid in ('','legacy-draft-key'):
  rejected=await c.client.post(path,data={**raw,'kunci':invalid})
  assert 'Identitas/kunci siklus tidak sah.' in rejected.text
  assert await snapshot(c,tid)==before
 c.state['timeout']=True;headers={'X-Timbangan-Kiriman':raw['kunci'],'X-Timbangan-Akun':'1'}
 accepted=await c.client.post(path,data=raw,headers=headers)
 assert accepted.status_code==200 and accepted.json()['tersimpan'],accepted.text
 after=await snapshot(c,tid);assert after['tickets']==1 and after['first']==3780 and after['second']==13810 and after['tare']==16
 replay=await c.client.post(path,data=raw,headers=headers)
 assert replay.json()==accepted.json() and await snapshot(c,tid)==after
 c.state['timeout']=False
 retry=await c.client.post(f'/timbangan/transaksi/{tid}/koreksi/sinkronisasi',data={'cycle_key':raw['kunci']})
 assert 'terkonfirmasi' in retry.text and await snapshot(c,tid)==after

async def test_flag_off_keeps_legacy_form_contract(ctx,monkeypatch):
 monkeypatch.setenv('TERAFLOW_SIKLUS_PENGIRIMAN_V2','0')
 r=await ctx.client.get('/timbangan/timbang/PENGIRIMAN?mode=native')
 assert 'data-simpan-luring' in r.text
 assert 'Mulai dari pengiriman PadiFlow' not in r.text
