"""Candidate only. Native HTTP and real DB, source/ack is an explicit fixture.

Peer fixtures test local guards; real paired authority proof is recorded separately.
"""
import asyncio,copy,json,os,re
from datetime import timedelta
from uuid import uuid4
from types import SimpleNamespace
import pytest,pytest_asyncio,httpx
from sqlalchemy import select,func,text
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from fastapi import FastAPI
from app import database
from app.database import Base
from app.models import Pelanggan
from app.timbangan import service,siklus_pengiriman as cycle,klien_produksi
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganAudit,TimbanganSiklusPengiriman as Binding,TimbanganKoreksiSiklus as Receipt
from app.timbangan.security import hash_sandi
from app.timbangan.web import pasang
from hmu_core import IntegrasiProdukPerusahaan,Perusahaan,ProdukAplikasiPerusahaan,User
from hmu_identitas.model import Akun

URL=os.getenv('TF_CYCLE_TEST_URL','sqlite+aiosqlite://')

def envelope(cid,kg=8000,version='a',tara='.05'):
 p=dict(perintah_id=11,kode_perintah='OUT-CYCLE-SYNTHETIC',pelanggan_id=71,pelanggan='Pemilik sumber sintetis')
 rows=[dict(**p,outgoing_item_id=101,jenis_kode='BERAS',nama='Beras sintetis',berat_kg=8000,jumlah_karung=320,tara_per_karung_kg=tara,satuan='karung',jumlah=320)]
 if kg==10000:rows.append(dict(**p,outgoing_item_id=102,jenis_kode='BERAS',nama='Tambahan tercatat dimuat',berat_kg=2000,jumlah_karung=80,tara_per_karung_kg=tara,satuan='karung',jumlah=80))
 src=dict(siklus_id=cid,versi_sumber=ord(version)-96,kiriman_id=7,kode_perintah=p['kode_perintah'],pelanggan=p['pelanggan'],nomor_polisi='B 123 UJ',sidik_sumber=version*64,penerima=[p],muatan=rows)
 return dict(contract=2,tiket_id=None,company_id=141,siklus_id=cid,perintah_id=11,kode_perintah=p['kode_perintah'],kiriman_id=7,pelanggan_id=71,versi_sumber=ord(version)-96,sidik_sumber=version*64,status='dimuat',sumber=src)

def fields(html):return dict(re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"',html))

@pytest_asyncio.fixture
async def ctx(monkeypatch):
 if not URL.startswith('postgresql'):assert URL=='sqlite+aiosqlite://'
 if URL.startswith('postgresql'):
  from sqlalchemy.engine import make_url
  u=make_url(URL);assert u.host=='127.0.0.1'and u.database=='tf_cycle_writer_owned'and u.username=='fixture'
 monkeypatch.setenv('HMU_COMPANY_ID','141');monkeypatch.setenv('HMU_RUANG_DATA','00000000-0000-4000-8000-000000000141');monkeypatch.setenv('TERAFLOW_SIKLUS_PENGIRIMAN_V2','1');monkeypatch.setenv('TIMBANGAN_SECRET_KEY','cycle-writer-synthetic-only')
 engine=create_async_engine(URL);S=async_sessionmaker(engine,expire_on_commit=False);monkeypatch.setattr(database,'SessionLocal',S)
 async with engine.begin()as c:
  await c.run_sync(Base.metadata.drop_all);await c.run_sync(Base.metadata.create_all)
  await c.execute(text('DROP TABLE IF EXISTS setelan_pabrik'));await c.execute(text('CREATE TABLE setelan_pabrik(kunci varchar(120) PRIMARY KEY,nilai text NOT NULL)'))
 async with S()as db:
  db.add(Perusahaan(id=141,kode='CYCLE-SYNTHETIC',nama='Perusahaan uji siklus',aktif=True));await db.flush();db.add(ProdukAplikasiPerusahaan(company_id=141,produk='teraflow',aktif=True,warisan=True));db.add(IntegrasiProdukPerusahaan(company_id=141,kode='padiflow_teraflow',aktif=True))
  db.add(User(id=11,nama='Operator bersama',role='admin',status='aktif'));await db.flush();db.add(Akun(id=31,user_id=11,username='cycle-operator',password_hash=hash_sandi('fixture-pass'),status='aktif',token_version=1));await db.flush()
  db.add(TimbanganAkun(id=1,username='cycle-operator',nama='Operator lokal',role='ADMIN',password_hash=hash_sandi('fixture-pass'),perangkat_kode='UJI',status='aktif',token_version=1,akun_id=31,user_id=11));db.add(TimbanganAkun(id=2,username='legacy',nama='Operator legacy',role='ADMIN',password_hash=hash_sandi('fixture-pass'),perangkat_kode='UJI',status='aktif',token_version=1));db.add(Pelanggan(id=71,nama_pelanggan='Pemilik sumber sintetis',kledo_contact_id=71001));await db.commit();await service.pastikan_jenis(db)
 app=FastAPI();pasang(app);client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://cycle.test',follow_redirects=True)
 sources={};acks=[];state=dict(timeout=False,lock_check=False)
 async def read(cid,who):
  assert who['actor_id']==31 and who['actor_version']==1
  return copy.deepcopy(sources[cid])
 async def ack(body,who):
  assert who['actor_id']==31
  # A separate transaction must lock/read ticket BEFORE HTTP returns.
  async with S()as db:
   if URL.startswith('postgresql'):await db.execute(text("SET LOCAL lock_timeout='500ms'"))
   t=await db.scalar(select(TimbanganTransaksi).where(TimbanganTransaksi.id==body['tiket_id']).with_for_update());assert service.versi_tiket(t)==body['versi_tiket']
  acks.append(copy.deepcopy(body))
  if state['timeout']:raise klien_produksi.ProduksiTakTersedia('synthetic response lost AFTER peer accepted key')
  return {**body,'selesai':True}
 async def prepare(*args):return'd'*64
 monkeypatch.setattr(cycle,'prepare_ack',prepare)
 monkeypatch.setattr(cycle,'read_source',read);monkeypatch.setattr(cycle,'read_cycle',read);monkeypatch.setattr(cycle,'send_ack',ack)
 r=await client.post('/timbangan/masuk',data=dict(username='cycle-operator',sandi='fixture-pass',perangkat='UJI',tujuan=''));assert r.status_code==200 and client.cookies, re.findall(r'<div class="pesan[^>]*>(.*?)</div>',r.text,re.S)
 try:yield SimpleNamespace(S=S,client=client,sources=sources,acks=acks,state=state,engine=engine)
 finally:
  await client.aclose()
  async with engine.begin()as c:await c.run_sync(Base.metadata.drop_all);await c.execute(text('DROP TABLE IF EXISTS setelan_pabrik'))
  await engine.dispose()

async def first(c,cid=None):
 cid=cid or str(uuid4());c.sources.setdefault(cid,envelope(cid))
 r=await c.client.get('/timbangan/timbang/PENGIRIMAN',params=dict(siklus_pengiriman_id=cid));assert r.status_code==200,r.text[:500]
 f=fields(r.text);assert f.get('siklus_pengiriman_id')==cid and f.get('segel_siklus'),r.text[:800]
 raw=dict(kunci=f['kunci'],siklus_pengiriman_id=cid,segel_siklus=f['segel_siklus'],berat_kg='3780',nomor_polisi='B 123 UJ',nama_sopir='Sopir sintetis',cara_timbang='DUA_KALI')
 h={'X-Timbangan-Kiriman':raw['kunci'],'X-Timbangan-Akun':'1'}
 r=await c.client.post('/timbangan/timbang/PENGIRIMAN',data=raw,headers=h);assert r.status_code==200 and r.json()['tersimpan'],r.text[:1000]
 async with c.S()as db:b=await db.get(Binding,(141,cid));assert b and b.transaksi_id;tid=b.transaksi_id
 async with c.S()as db:t=await db.get(TimbanganTransaksi,tid);assert t.pelanggan_id==c.sources[cid]['pelanggan_id'] and t.supplier_id is None
 c.sources[cid]['tiket_id']=tid
 return cid,tid,raw

async def completed(c):
 cid,tid,_=await first(c)
 f=fields((await c.client.get(f'/timbangan/tiket/{tid}?mode=native')).text);raw=dict(kunci=f['kunci'],berat_kg='13810',waktu=f['waktu'],aksi='selesai');h={'X-Timbangan-Kiriman':raw['kunci'],'X-Timbangan-Akun':'1'}
 preview=await c.client.post(f'/timbangan/tiket/{tid}/pratinjau',data=raw);assert preview.status_code==200,preview.text;raw['cycle_proof']=preview.json()['cycle_proof']
 r=await c.client.post(f'/timbangan/tiket/{tid}',data=raw,headers=h);assert r.status_code==200 and r.json()['tersimpan'],r.text[:1000]
 async with c.S()as db:t=await db.get(TimbanganTransaksi,tid);assert t.selesai and float(t.total_tara_kg)==16 and float(t.berat_barang_kg)==10014
 return cid,tid

async def correction(c,cid,tid):
 path=f'/timbangan/transaksi/{tid}/koreksi';f=fields((await c.client.get(path)).text)
 data=dict(versi=f['versi'],cycle_key=f['cycle_key'],perbarui_muatan='1',alasan='Acuan normatif 10t dikonfirmasi; hasil ukur tetap')
 p=await c.client.post(path+'/pratinjau',data=data);assert p.status_code==200,p.text[:1200];data['cycle_proof']=p.json()['cycle_proof'];assert data['cycle_proof'];return path,data

async def snapshot(c,tid):
 async with c.S()as db:
  t=await db.get(TimbanganTransaksi,tid)
  return dict(ticket=t.id,kode=t.kode,first=float(t.timbang1_kg),second=float(t.timbang2_kg or 0),tare=float(t.total_tara_kg or 0),goods=float(t.berat_barang_kg or 0),reference=float(t.berat_acuan_kg or 0),delta=float(t.selisih_kg or 0),revisions=t.jumlah_revisi or 0,audits=await db.scalar(select(func.count()).select_from(TimbanganAudit).where(TimbanganAudit.aksi=='KOREKSI')),tickets=await db.scalar(select(func.count()).select_from(TimbanganTransaksi)))

async def test_normative_reference_8_to_10_preserves_physical_tare_and_timeout_retry(ctx):
 c=ctx;cid,tid=await completed(c);before=await snapshot(c,tid)
 c.sources[cid]=envelope(cid,10000,'b',tara='.99');c.sources[cid]['tiket_id']=tid;path,data=await correction(c,cid,tid);c.state['timeout']=True
 r=await c.client.post(path,data=data);assert 'verifikasi PadiFlow tertunda' in r.text,r.text[:1000]
 after=await snapshot(c,tid);assert after['reference']==10000 and after['delta']==14 and after['revisions']==after['audits']==1
 for k in ('ticket','kode','first','second','tare','goods','tickets'):assert before[k]==after[k],k
 c.state['timeout']=False;r=await c.client.post(path,data=data);assert 'terkonfirmasi' in r.text;assert await snapshot(c,tid)==after
 assert c.acks[-1]==c.acks[-2] # same durable peer key/body despite lost acknowledgement
 detail=(await c.client.get(f'/timbangan/transaksi/{tid}?mode=native')).text
 assert 'Pemilik sumber sintetis' in detail and '320 karung pada acuan PadiFlow' in detail and '80 karung pada acuan PadiFlow' in detail and '320 karung ×' in detail

async def test_source_changes_after_preview_rejected_without_write(ctx):
 c=ctx;cid,tid=await completed(c);c.sources[cid]=envelope(cid,10000,'b');c.sources[cid]['tiket_id']=tid;path,data=await correction(c,cid,tid);before=await snapshot(c,tid)
 c.sources[cid]['versi_sumber']=3;r=await c.client.post(path,data=data);assert 'Sumber berubah sejak pratinjau' in r.text and await snapshot(c,tid)==before

async def test_required_version_key_proof_owner_and_wrong_cycle(ctx):
 c=ctx;cid,tid=await completed(c);c.sources[cid]=envelope(cid,10000,'b');c.sources[cid]['tiket_id']=tid;path,data=await correction(c,cid,tid);before=await snapshot(c,tid)
 for change in ({'versi':''},{'cycle_key':''},{'cycle_proof':''},{'cycle_proof':data['cycle_proof']+'x'},{'timbang2_kg':'14000'}):
  await c.client.post(path,data={**data,**change});assert await snapshot(c,tid)==before
 c.sources[cid]['pelanggan_id']=72
 r=await c.client.post(path+'/pratinjau',data=data);assert r.status_code==422

async def test_same_cycle_new_retry_key_same_ticket_distinct_cycle_same_shipment(ctx,monkeypatch):
 c=ctx;cid,tid,raw=await first(c);now=service.sekarang();monkeypatch.setattr(service,'sekarang',lambda:now+timedelta(days=1))
 key=str(uuid4());r=await c.client.post('/timbangan/timbang/PENGIRIMAN',data={**raw,'kunci':key},headers={'X-Timbangan-Kiriman':key,'X-Timbangan-Akun':'1'});assert r.json()['tersimpan']
 cid2,tid2,_=await first(c);assert cid2!=cid and tid2!=tid
 async with c.S()as db:assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==2
 # Identical owner/plate/weights, same shipment, different immutable source cycle.

async def test_noop_ack_releases_lock_and_legacy_pending_is_explicit(ctx):
 c=ctx;cid,tid=await completed(c);path,data=await correction(c,cid,tid);before=await snapshot(c,tid);c.state['timeout']=True
 await c.client.post(path,data=data);assert await snapshot(c,tid)==before
 await c.client.post('/timbangan/masuk',data=dict(username='legacy',sandi='fixture-pass',perangkat='UJI',tujuan=''))
 r=await c.client.post(path+'/sinkronisasi',data=dict(cycle_key=data['cycle_key']));assert 'belum tertaut' in r.text;assert await snapshot(c,tid)==before

@pytest.mark.skipif(not URL.startswith('postgresql'),reason='Real locking/concurrency requires owned PostgreSQL')
async def test_concurrent_first_and_correction_have_one_canonical_write(ctx):
 c=ctx;cid=str(uuid4());c.sources[cid]=envelope(cid);f=fields((await c.client.get('/timbangan/timbang/PENGIRIMAN',params=dict(siklus_pengiriman_id=cid))).text)
 data=dict(siklus_pengiriman_id=cid,segel_siklus=f['segel_siklus'],berat_kg='3780',nomor_polisi='B 123 UJ',nama_sopir='Sopir sintetis',cara_timbang='DUA_KALI')
 async def submit():
  key=str(uuid4());return await c.client.post('/timbangan/timbang/PENGIRIMAN',data={**data,'kunci':key},headers={'X-Timbangan-Kiriman':key,'X-Timbangan-Akun':'1'})
 results=await asyncio.gather(submit(),submit(),submit());assert all(r.json().get('tersimpan')for r in results),[r.text for r in results]
 async with c.S()as db:assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==1
 # Complete via same canonical Native entry, then concurrent identical correction.
 async with c.S()as db:b=await db.get(Binding,(141,cid));tid=b.transaksi_id
 c.sources[cid]['tiket_id']=tid
 f=fields((await c.client.get(f'/timbangan/tiket/{tid}?mode=native')).text)
 body=dict(kunci=f['kunci'],berat_kg='13810',waktu=f['waktu'],aksi='selesai');p=await c.client.post(f'/timbangan/tiket/{tid}/pratinjau',data=body);assert p.status_code==200,p.text;body['cycle_proof']=p.json()['cycle_proof']
 r=await c.client.post(f'/timbangan/tiket/{tid}',data=body,headers={'X-Timbangan-Kiriman':f['kunci'],'X-Timbangan-Akun':'1'});assert r.json()['tersimpan']
 c.sources[cid]=envelope(cid,10000,'b');c.sources[cid]['tiket_id']=tid;path,body=await correction(c,cid,tid)
 results=await asyncio.gather(c.client.post(path,data=body),c.client.post(path,data=body));assert all('Koreksi' in r.text for r in results)
 after=await snapshot(c,tid);assert after['tickets']==after['audits']==after['revisions']==1

async def test_v2_prototype_cannot_bind_source_cycle(ctx):
 c=ctx;cid=str(uuid4());c.sources[cid]={'contract':2,'siklus_timbang_id':'timbangan:141:kunci:old-key'}
 r=await c.client.get('/timbangan/timbang/PENGIRIMAN',params=dict(siklus_pengiriman_id=cid));assert 'kontrak sumber berubah' in r.text
 async with c.S()as db:assert await db.scalar(select(func.count()).select_from(Binding))==0

async def test_order_version_alone_does_not_change_actual_reference(ctx):
 c=ctx;cid,tid=await completed(c);before=await snapshot(c,tid)
 # Order revision +2t changes source version, actual confirmed load remains 8t.
 c.sources[cid]['versi_sumber']=2;path,data=await correction(c,cid,tid)
 await c.client.post(path,data=data);assert await snapshot(c,tid)==before

async def test_revoked_shared_actor_and_wrong_owner_cannot_write(ctx):
 c=ctx;cid,tid,raw=await first(c)
 key=str(uuid4());r=await c.client.post('/timbangan/timbang/PENGIRIMAN',data={**raw,'supplier_id':'72','kunci':key},headers={'X-Timbangan-Kiriman':key,'X-Timbangan-Akun':'1'});assert not r.json()['tersimpan']
 async with c.S()as db:a=await db.get(Akun,31);a.token_version+=1;await db.commit()
 r=await c.client.post('/timbangan/timbang/PENGIRIMAN',data=raw,headers={'X-Timbangan-Kiriman':raw['kunci'],'X-Timbangan-Akun':'1'});assert r.status_code==401
 async with c.S()as db:assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==1

async def test_reopened_load_and_foreign_company_rejected(ctx):
 c=ctx;cid,tid=await completed(c);before=await snapshot(c,tid);path=f'/timbangan/transaksi/{tid}/koreksi';v=fields((await c.client.get(path)).text)['versi']
 c.sources[cid]['status']='memuat';r=await c.client.post(path+'/pratinjau',data=dict(perbarui_muatan='1',versi=v));assert r.status_code==422
 c.sources[cid]['status']='dimuat';c.sources[cid]['company_id']=999;r=await c.client.post(path+'/pratinjau',data=dict(perbarui_muatan='1',versi=v));assert r.status_code==422
 assert await snapshot(c,tid)==before

async def test_additive_migration_keeps_legacy_and_refuses_destructive_rollback(ctx):
 import importlib.util
 from alembic.migration import MigrationContext
 from alembic.operations import Operations
 from sqlalchemy import inspect
 c=ctx
 async with c.S()as db:
  a=await db.get(TimbanganAkun,1)
  old=await service._simpan_timbang_pertama_native(db,akun=a,data=service.InputTimbang(kunci=str(uuid4()),arah='KELUAR',jenis_kode='PENGIRIMAN',berat_kg=3780,nomor_polisi='B 123 UJ',nama_sopir='Sopir sintetis'))
  legacy_id=old.id
 spec=importlib.util.spec_from_file_location('cycle_migration','migrations/versions/0052_siklus_pengiriman.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 async with c.engine.begin()as con:
  await con.execute(text('DROP TABLE timbangan_koreksi_siklus'));await con.execute(text('DROP TABLE timbangan_siklus_pengiriman'))
  def upgrade(sync):m.op=Operations(MigrationContext.configure(sync));m.upgrade();assert set(inspect(sync).get_pk_constraint('timbangan_siklus_pengiriman')['constrained_columns'])=={'company_id','siklus_id'}
  await con.run_sync(upgrade)
 async with c.S()as db:
  assert await db.get(TimbanganTransaksi,legacy_id) and await db.scalar(select(func.count()).select_from(Binding))==0
 await first(c)
 async with c.engine.begin()as con:
  def refuse(sync):
   m.op=Operations(MigrationContext.configure(sync))
   with pytest.raises(RuntimeError,match='rollback'):m.downgrade()
  await con.run_sync(refuse)

async def test_bound_identity_cannot_be_moved_by_existing_admin_type_action(ctx):
 c=ctx;cid,tid=await completed(c);before=await snapshot(c,tid)
 r=await c.client.post(f'/timbangan/transaksi/{tid}/jenis',data=dict(jenis_kode='BEBAS',alasan='Synthetic attempted reclassification'))
 assert await snapshot(c,tid)==before
 async with c.S()as db:
  t=await db.get(TimbanganTransaksi,tid);a=await db.get(TimbanganAkun,1)
  with pytest.raises(service.LayananError,match='Siklus tertaut'):await service.ubah_jenis(db,akun=a,trx=t,jenis_kode='BEBAS',alasan='Synthetic guard')
  assert t.arah=='KELUAR' and t.jenis_kode=='PENGIRIMAN'

@pytest.mark.skipif(os.getenv('TF_CYCLE_BROWSER')!='1',reason='Official targeted Chromium gate only')
@pytest.mark.parametrize('width',[390,1280])
async def test_operator_browser_preview_save_pending_retry_detail(ctx,width):
 import uvicorn,socket
 from playwright.async_api import async_playwright
 from profil_browser import konteks
 c=ctx;cid,tid=await completed(c);c.sources[cid]=envelope(cid,10000,'b',tara='.99');c.sources[cid]['tiket_id']=tid;c.state['timeout']=True
 app=FastAPI();pasang(app)
 with socket.socket()as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
 server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error'));task=asyncio.create_task(server.serve());origin=f'http://127.0.0.1:{port}'
 while not server.started:await asyncio.sleep(.05)
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch();context=await browser.new_context(**konteks(pw,width,900));await context.add_cookies([dict(name=k,value=v,url=origin)for k,v in c.client.cookies.items()]);page=await context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   try:
    await page.goto(origin+f'/timbangan/transaksi/{tid}/koreksi')
    assert await page.locator('[name=timbang1_kg]').evaluate('(e)=>e.readOnly')
    await page.locator('.kc-documents > summary').click();await page.locator('[name=perbarui_muatan]').check()
    await page.wait_for_function('Boolean(document.querySelector("[name=cycle_proof]").value)')
    assert '10.000' in await page.locator('[data-cf-hasil]').inner_text()
    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    await page.locator('[name=alasan]').first.fill('Acuan normatif 10t dikonfirmasi; hasil fisik tetap')
    await page.get_by_role('button',name='Simpan koreksi',exact=True).click();await page.wait_for_url(f'**/timbangan/transaksi/{tid}?ok=*')
    await page.wait_for_function('document.querySelector("main")?.textContent.includes("10.014")')
    assert 'tertunda' in __import__('urllib.parse',fromlist=['unquote']).unquote(page.url)
    after=await snapshot(c,tid);assert (after['reference'],after['tare'],after['goods'],after['audits'])==(10000,16,10014,1)
    c.state['timeout']=False
    await page.goto(origin+f'/timbangan/transaksi/{tid}/koreksi');await page.get_by_role('button',name='Coba verifikasi lagi',exact=True).click();await page.wait_for_url(f'**/timbangan/transaksi/{tid}?ok=*')
    assert 'terkonfirmasi' in __import__('urllib.parse',fromlist=['unquote']).unquote(page.url)
    assert await snapshot(c,tid)==after
    assert not errors,errors
   finally:await context.close();await browser.close()
 finally:server.should_exit=True;await task

async def test_peer_extra_financial_fields_never_enter_browser_proof(ctx):
 c=ctx;cid=str(uuid4());c.sources[cid]=envelope(cid);c.sources[cid]['harga']=999999;c.sources[cid]['sumber']['muatan'][0]['hpp']=888888
 r=await c.client.get('/timbangan/timbang/PENGIRIMAN',params=dict(siklus_pengiriman_id=cid));proof=fields(r.text)['segel_siklus'];d=cycle.open_seal(proof)
 assert 'harga' not in json.dumps(d) and 'hpp' not in json.dumps(d) and '999999' not in r.text and '888888' not in r.text

async def test_cycle_can_start_before_loading_but_cannot_finish_unconfirmed_actual(ctx):
 c=ctx;cid=str(uuid4());c.sources[cid]=envelope(cid);c.sources[cid].update(status='memuat',sumber=None,sidik_sumber=None)
 f=fields((await c.client.get('/timbangan/timbang/PENGIRIMAN',params=dict(siklus_pengiriman_id=cid))).text);key=f['kunci']
 body=dict(kunci=key,siklus_pengiriman_id=cid,segel_siklus=f['segel_siklus'],berat_kg='3780',nomor_polisi='B 123 UJ',nama_sopir='Sopir sintetis')
 r=await c.client.post('/timbangan/timbang/PENGIRIMAN',data=body,headers={'X-Timbangan-Kiriman':key,'X-Timbangan-Akun':'1'});assert r.json()['tersimpan']
 async with c.S()as db:b=await db.get(Binding,(141,cid));tid=b.transaksi_id
 c.sources[cid]['tiket_id']=tid
 f=fields((await c.client.get(f'/timbangan/tiket/{tid}?mode=native')).text);raw=dict(kunci=f['kunci'],berat_kg='13810',waktu=f['waktu'],aksi='selesai');h={'X-Timbangan-Kiriman':f['kunci'],'X-Timbangan-Akun':'1'}
 r=await c.client.post(f'/timbangan/tiket/{tid}',data=raw,headers=h);assert not r.json()['tersimpan']
 r=await c.client.post(f'/timbangan/tiket/{tid}',data={**raw,'aksi':'sementara'},headers=h);assert r.json()['tersimpan']
 async with c.S()as db:t=await db.get(TimbanganTransaksi,tid);assert t.status_tiket=='TERBUKA' and float(t.timbang2_kg)==13810 and t.berat_barang_kg is None


async def test_second_preview_bound_to_source_weight_and_ticket_before_native_write(ctx):
 c=ctx;cid,tid,_=await first(c)
 f=fields((await c.client.get(f'/timbangan/tiket/{tid}')).text)
 raw=dict(kunci=f['kunci'],berat_kg='13810',waktu=f['waktu'],aksi='selesai')
 before=await snapshot(c,tid)
 p=await c.client.post(f'/timbangan/tiket/{tid}/pratinjau',data=raw);assert p.status_code==200,p.text
 proof=p.json()['cycle_proof'];h={'X-Timbangan-Kiriman':raw['kunci'],'X-Timbangan-Akun':'1'}
 for extra in ({'cycle_proof':''},{'cycle_proof':proof,'berat_kg':'13811'}):
  r=await c.client.post(f'/timbangan/tiket/{tid}',data={**raw,**extra},headers=h);assert not r.json()['tersimpan'] and await snapshot(c,tid)==before
 c.sources[cid]['versi_sumber']=2
 r=await c.client.post(f'/timbangan/tiket/{tid}',data={**raw,'cycle_proof':proof},headers=h);assert not r.json()['tersimpan'] and await snapshot(c,tid)==before

async def test_same_shipment_recipient_without_allocation_keeps_identity(ctx):
 c=ctx;cid=str(uuid4());e=envelope(cid)
 second=dict(perintah_id=12,kode_perintah='OUT-SECOND',pelanggan_id=72,pelanggan='Penerima kedua')
 e['sumber']['penerima'].append(second);e['pelanggan_id']=None
 c.sources[cid]=e
 _,tid,_=await first(c,cid)
 p=await c.client.post(f'/timbangan/tiket/{tid}/pratinjau',data=dict(berat_kg='11796'));assert p.status_code==200,p.text
 proof=cycle.open_seal(p.json()['cycle_proof']);assert proof['envelope']['sumber']['penerima']==e['sumber']['penerima']
 from app.timbangan import pengiriman
 assert len(pengiriman.kelompok(proof['envelope']['sumber']))==2


async def test_flag_rollback_retains_pending_receipt_read_and_idempotent_retry(ctx,monkeypatch):
 c=ctx;cid,tid=await completed(c);c.sources[cid]=envelope(cid,10000,'b');c.sources[cid]['tiket_id']=tid
 path,body=await correction(c,cid,tid);c.state['timeout']=True
 await c.client.post(path,data=body);before=await snapshot(c,tid)
 monkeypatch.setenv('TERAFLOW_SIKLUS_PENGIRIMAN_V2','0')
 page=await c.client.get(f'/timbangan/transaksi/{tid}');assert 'Verifikasi PadiFlow tertunda' in page.text
 c.state['timeout']=False
 replay=await c.client.post(path+'/sinkronisasi',data=dict(cycle_key=body['cycle_key']));assert 'terkonfirmasi' in replay.text and await snapshot(c,tid)==before
 new=await c.client.get('/timbangan/timbang/PENGIRIMAN',params=dict(siklus_pengiriman_id=str(uuid4())));assert 'belum diaktifkan' in new.text and await snapshot(c,tid)==before
