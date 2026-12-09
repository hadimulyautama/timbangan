import os,sys,json,asyncio,time
from pathlib import Path
from decimal import Decimal
ROOT=Path(os.environ['UJI_SHIP_OUT']).resolve();SOURCE=Path(__file__).resolve().parents[2];sys.path.insert(0,str(SOURCE));sys.path.insert(0,str(SOURCE/'tests/timbangan'))
import httpx,asyncpg
from fastapi import FastAPI
from sqlalchemy import text,select
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database,models
from hmu_core import User,Warehouse,LokasiPabrik,PenempatanGudang
from hmu_identitas.model import Akun as ProduksiAkun
from hmu_core import Perusahaan,KeanggotaanPerusahaan,ProdukAplikasiPerusahaan,AksesProdukAnggota,IntegrasiProdukPerusahaan
from hmu_identitas.ruang_data import pasang_pagar
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganCetak,TimbanganAudit
from app.timbangan import service,security,riwayat_rust as reader,pengiriman
from app.timbangan.web import pasang
from test_pengiriman_gabungan import payload
from app.timbangan.detail.persistence.pengiriman_dao import decode
from jsonschema import Draft202012Validator,FormatChecker
COMPANY=int(os.environ['FIXTURE_COMPANY']);ROOM=os.environ['HMU_RUANG_DATA']
engine=create_async_engine(os.environ['DATABASE_URL']);Session=async_sessionmaker(engine,expire_on_commit=False);database.SessionLocal=Session
app=FastAPI();pasang(app)
@app.post('/_fixture_provider/{mode}')
async def fixture_provider(mode:str):
 assert mode in ('normal','timeout')
 async with httpx.AsyncClient(base_url=os.environ['PRODUKSI_API_URL'],trust_env=False) as c:
  response=await c.post('/_fixture_mode/'+mode);assert response.status_code==200
 return {'mode':mode}
@app.post('/_fixture_session/{version}')
async def fixture_session(version:int):
 assert version in (1,2)
 async with Session() as db:await db.execute(text('UPDATE produksi_akun SET token_version=:v WHERE id=11'),dict(v=version));await db.commit()
 return {'version':version}

async def fingerprint():
 async with engine.connect() as c:
  out={}
  for t in await c.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")):
   assert t.replace('_','').isalnum()
   out[t]=list((await c.execute(text('SELECT count(*),md5(coalesce(string_agg(md5(row_to_json(x)::text),\'\' ORDER BY md5(row_to_json(x)::text)),\'\')) FROM "'+t+'" x'))).one())
  return out
async def main():
 process=None;log=None
 try:
  async with engine.begin() as c:
   await c.run_sync(database.Base.metadata.create_all)
   await c.execute(text('CREATE TABLE IF NOT EXISTS setelan_pabrik(kunci TEXT PRIMARY KEY,nilai TEXT NOT NULL)'))
   await c.execute(text('CREATE TABLE IF NOT EXISTS outgoing_records(id INTEGER PRIMARY KEY,kode TEXT,status TEXT,kiriman_id INTEGER,timbangan_transaksi_id INTEGER)'))
   await c.execute(text('CREATE TABLE IF NOT EXISTS kiriman_keluar(id INTEGER PRIMARY KEY,timbangan_transaksi_id INTEGER)'))
  async with Session() as db:
   db.add(Perusahaan(id=COMPANY,kode='FIX'+str(COMPANY),nama='Perusahaan sintetis '+str(COMPANY),aktif=True));db.add_all([Warehouse(id=1,nama_gudang='Gudang1',kode_fungsi='g1',aktif=True),Warehouse(id=2,nama_gudang='Gudang2',kode_fungsi='g2',aktif=True)]);await db.flush()
   db.add(LokasiPabrik(id=1,company_id=COMPANY,kode='fixture',nama='Lokasi sintetis'));await db.flush()
   db.add_all([PenempatanGudang(warehouse_id=i,company_id=COMPANY,lokasi_pabrik_id=1) for i in (1,2)]);await db.flush()
   await db.execute(text('INSERT INTO setelan_pabrik VALUES(:k,:v)'),dict(k='ruang_data_perusahaan',v=json.dumps(dict(company_id=COMPANY,ruang_id=ROOM,sesi_lama_sampai=0))))
   for i,role in [(1,'operator'),(2,'admin'),(3,'superadmin')]:
    db.add(User(id=i,nama='Uji'+str(i),role=role,default_warehouse_id=2,status='aktif'));await db.flush()
    db.add(ProduksiAkun(id=10+i,user_id=i,username='u'+str(i),password_hash='not-a-login',status='aktif',token_version=1));await db.flush()
    db.add(TimbanganAkun(id=100+i,akun_id=10+i,user_id=i,username='u'+str(i),nama='Uji'+str(i),role='PETUGAS' if i==1 else 'ADMIN' if i==2 else 'SUPERADMIN',status='aktif',perangkat_kode='P'+str(i),token_version=99))
    if i!=3:db.add(KeanggotaanPerusahaan(company_id=COMPANY,user_id=i,peran=role,aktif=True))
   for product in ('padiflow','teraflow'):db.add(ProdukAplikasiPerusahaan(company_id=COMPANY,produk=product,aktif=True,warisan=False))
   db.add(IntegrasiProdukPerusahaan(company_id=COMPANY,kode='padiflow_teraflow',aktif=True));await db.flush()
   for i,role in [(1,'operator'),(2,'admin')]:
    for product in ('padiflow','teraflow'):db.add(AksesProdukAnggota(company_id=COMPANY,user_id=i,produk=product,peran=role,aktif=True))
   await service.pastikan_jenis(db);await db.commit()
  async with Session() as db:
   if COMPANY==42:await db.execute(text("SELECT setval(pg_get_serial_sequence('timbangan_transaksi','id'),98,true)"))
   a=await db.get(TimbanganAkun,101)
   t=await service.simpan_timbang_pertama(db,akun=a,data=service.InputTimbang(kunci='fixture-'+str(COMPANY),arah='KELUAR',jenis_kode='PENGIRIMAN',berat_kg=5000,nomor_polisi='B 1234 UJ',nama_sopir='Sopir sintetis'))
   p=payload()
   for x in p['penerima']:
    x['pelanggan']='COMPANY-'+str(COMPANY)+'-'+x['pelanggan'];x['kode_perintah']='C'+str(COMPANY)+'-'+x['kode_perintah']
   for x in p['muatan']:
    x['pelanggan']='COMPANY-'+str(COMPANY)+'-'+x['pelanggan'];x['kode_perintah']='C'+str(COMPANY)+'-'+x['kode_perintah']
   t=await service.simpan_timbang_kedua(db,akun=a,kode=t.kode,berat_kg=9018.5,pengiriman_snapshot=p)
   tid=t.id;assert tid==(1 if COMPANY==41 else 99)
   await db.execute(text('INSERT INTO kiriman_keluar(id,timbangan_transaksi_id) VALUES(3,:tid)'),dict(tid=tid))
   if os.environ.get('UJI_SHIP_CANONICAL')=='1':
    insert="INSERT INTO outgoing_records(id,kode,status,kiriman_id,tanggal,waktu,input_by,created_at,updated_at) VALUES(:id,:kode,:status,3,current_date,now(),1,now(),now())"
   else:insert="INSERT INTO outgoing_records(id,kode,status,kiriman_id) VALUES(:id,:kode,:status,3)"
   for ident,status in [(11,'dimuat'),(12,'selesai')]:await db.execute(text(insert),dict(id=ident,kode='C'+str(COMPANY)+'-OUT-UJI-'+str(ident-11),status=status))
   await db.commit()
  pasang_pagar(engine,wajib=True)
  log=(ROOT/f'provider-{COMPANY}.log').open('w')
  process=await asyncio.create_subprocess_exec(os.environ['FIXTURE_PROVIDER_PYTHON'],str(Path(__file__).with_name('pf_fixture_server.py')),env=os.environ,stdout=log,stderr=log)
  async with httpx.AsyncClient(trust_env=False) as c:
   for _ in range(100):
    try:
     if (await c.get(os.environ['PRODUKSI_API_URL']+'/_fixture_ready')).status_code==200:break
    except httpx.HTTPError:pass
    assert process.returncode is None
    await asyncio.sleep(.1)
   else:raise AssertionError('Provider not ready')
  await reader.mulai();assert reader._PROSES is not None
  before=await fingerprint();results=[]
  spec=json.loads((SOURCE/'contracts/openapi/detail-pengiriman-v1.json').read_text());validator=Draft202012Validator({'$ref':'#/components/schemas/Detail','components':spec['components']},format_checker=FormatChecker())
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False) as c:
   for i in (1,2,3):
    c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(10+i,versi=1))
    back=f'/timbangan/transaksi?hal=2&per_halaman=20&cari=fixture#rh-tiket-{tid}'
    r=await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid,'kembali':back})
    assert r.status_code==200,(r.status_code,r.text)
    data=r.json();assert data['state']=='detail',data
    validator.validate(data);t=data['ticket'];assert t['berat_barang_kg']=='4000.000' and t['pengiriman']['total_acuan']=='4000'
    assert len(t['pengiriman']['kelompok'])==2 and [Decimal(g['subtotal']) for g in t['pengiriman']['kelompok']]==[Decimal(1500),Decimal(2500)]
    assert all('COMPANY-'+str(COMPANY) in g['pelanggan'] for g in t['pengiriman']['kelompok'])
    assert t['status_padiflow']['state']=='read' and t['status_padiflow']['data']['kode']=='menunggu'
    assert data['back_href']==back and r.headers['x-teraflow-detail-reader']=='laravel-rust'
    if i==1:(ROOT/f'entry-data-{COMPANY}.json').write_text(json.dumps(data,indent=2))
    assert '_snapshot' not in json.dumps(data)
    results.append(dict(role=i,state=data['state'],status=t['status_padiflow']['data']['kode']))
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   async with Session() as db:
    await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE user_id=1 AND produk='padiflow'"));await db.commit()
   denied=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()
   assert denied['state']=='detail' and denied['ticket']['status_padiflow']=={'state':'forbidden','data':None} and denied['ticket']['berat_barang_kg']=='4000.000'
   async with Session() as db:
    await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE user_id=1 AND produk='padiflow'"));await db.commit()
    await db.execute(text("UPDATE outgoing_records SET status='fixture_unknown' WHERE id=11"));await db.commit()
   unknown=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()
   assert unknown['ticket']['status_padiflow']['state']=='read' and unknown['ticket']['status_padiflow']['data']['kode']=='tidak_pasti'
   async with Session() as db:await db.execute(text("UPDATE outgoing_records SET status='dimuat' WHERE id=11"));await db.commit()
   async with httpx.AsyncClient(base_url=os.environ['PRODUKSI_API_URL'],trust_env=False) as controls:
    await controls.post('/_fixture_mode/timeout')
    timeout=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()
    assert timeout['ticket']['status_padiflow']=={'state':'unavailable','data':None} and timeout['ticket']['berat_barang_kg']=='4000.000'
    await controls.post('/_fixture_mode/normal')
   recovered=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()
   assert recovered['ticket']['status_padiflow']['data']['kode']=='menunggu'
   async with Session() as db:await db.execute(text('UPDATE produksi_akun SET token_version=2 WHERE id=11'));await db.commit()
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).status_code==401
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=2))
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()['ticket']['status_padiflow']['data']['kode']=='menunggu'
   async with Session() as db:await db.execute(text('UPDATE produksi_akun SET token_version=1 WHERE id=11'));await db.commit()
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   native=await c.get(f'/timbangan/transaksi/{tid}',params={'mode':'native','kembali':back})
   assert native.status_code==200 and 'data-detail-keluar' in native.text and '2 pelanggan · 4 baris barang' in native.text
   for version in (1,2,3):
    old=await c.get(f'/timbangan/api/v{version}/detail',params={'id':tid})
    assert old.status_code==200 and old.json()['state']=='native' and old.json()['contract']==version
   async with Session() as db:await db.execute(text("UPDATE outgoing_records SET status='batal' WHERE id=11"));await db.commit()
   cancelled=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()
   assert cancelled['ticket']['status_padiflow']['data']['kode']=='terverifikasi' and cancelled['ticket']['berat_barang_kg']=='4000.000'
   async with Session() as db:await db.execute(text("UPDATE outgoing_records SET status='dimuat' WHERE id=11"));await db.commit()
   # Exact Rust DTO codec and whole-page fallback on unsupported stored records.
   from app.timbangan.detail.persistence import pengiriman_dao as shipping_dao
   from copy import deepcopy
   import base64,hashlib,hmac
   proof=dict(company_id=COMPANY,ruang_id=ROOM,actor=101,role='PETUGAS',exp=int(time.time())+2,path='/timbangan/api/v1/detail-pengiriman',contract=1,params={'id':tid})
   def signed(change=None):
    data={**proof,**(change or {}),'exp':int(time.time())+2}
    encoded=base64.urlsafe_b64encode(json.dumps(data,separators=(',',':')).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(reader._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    return {'x-riwayat-proof':encoded,'x-riwayat-signature':sig}
   raw=(await reader._KLIEN.get('/api/v1/detail-pengiriman',headers=signed())).json()
   (ROOT/f'raw-shipping-{COMPANY}.json').write_text(json.dumps(raw,indent=2))
   decoded=shipping_dao.decode(deepcopy(raw),tid);assert '_snapshot' not in decoded['ticket']['pengiriman']
   assert (await reader._KLIEN.get('/api/v1/detail-pengiriman')).status_code==403
   for change in ({'company_id':99999},{'ruang_id':'wrong'},{'path':'/timbangan/api/v3/detail'},{'role':'viewer'},{'actor':0}):
    assert (await reader._KLIEN.get('/api/v1/detail-pengiriman',headers=signed(change))).status_code==403
   async with Session() as db:
    original=(await db.execute(text('SELECT status_tiket,status_transaksi,lintasan_transfer,pengiriman_pk_id,pengiriman_snapshot FROM timbangan_transaksi WHERE id=:id'),dict(id=tid))).mappings().one()
   for column,value in [('status_tiket','TERBUKA'),('status_transaksi','VOID'),('lintasan_transfer','"G1_G2"'),('pengiriman_pk_id',999),('pengiriman_snapshot',None)]:
    async with Session() as db:await db.execute(text(f'UPDATE timbangan_transaksi SET {column}=:v WHERE id=:id'),dict(v=value,id=tid));await db.commit()
    unsupported=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()
    assert unsupported['state']=='native' and unsupported['ticket'] is None,(column,unsupported)
    async with Session() as db:await db.execute(text(f'UPDATE timbangan_transaksi SET {column}=:v WHERE id=:id'),dict(v=json.dumps(original[column]) if column=='pengiriman_snapshot' else original[column],id=tid));await db.commit()
   snapshot=original['pengiriman_snapshot']
   async def set_snapshot(value):
    async with Session() as db:await db.execute(text('UPDATE timbangan_transaksi SET pengiriman_snapshot=CAST(:v AS json) WHERE id=:id'),dict(v=json.dumps(value),id=tid));await db.commit()
   for field,bad in [('berat_kg','NaN'),('nama',{'bad':'shape'}),('kualitas_id',True)]:
    corrupt=deepcopy(snapshot);corrupt['muatan'][0][field]=bad;await set_snapshot(corrupt)
    assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()['state']=='native'
   same=deepcopy(snapshot)
   for group in same['penerima']:group['pelanggan']='Nama Sama'
   for row in same['muatan']:row['pelanggan']='Nama Sama'
   await set_snapshot(same)
   same_result=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()
   assert [g['pelanggan_id'] for g in same_result['ticket']['pengiriman']['kelompok']]==[71,72]
   assert [g['subtotal'] for g in same_result['ticket']['pengiriman']['kelompok']]==['1500','2500']
   await set_snapshot(snapshot)
   os.environ['TERAFLOW_REACT_DETAIL_PENGIRIMAN']='0'
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()['state']=='native'
   os.environ.pop('TERAFLOW_REACT_DETAIL_PENGIRIMAN')
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).headers['x-teraflow-detail-reader']=='laravel-rust'
   concurrent=await asyncio.gather(*(c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid}) for _ in range(6)))
   assert all(r.status_code==200 and r.json()['ticket']['status_padiflow']['state']=='read' for r in concurrent)
   async with Session() as db:
    pool=[list(x) for x in (await db.execute(text("SELECT application_name,state,count(*) FROM pg_stat_activity WHERE datname=current_database() AND application_name IN ('teraflow-riwayat-laravel-rust','padiflow-pelanggan-laravel-rust') GROUP BY application_name,state"))).all()]
   for app_name in ('teraflow-riwayat-laravel-rust','padiflow-pelanggan-laravel-rust'):
    assert sum(n for a,state,n in pool if a==app_name)<=2
   assert all(state!='idle in transaction' for _,state,_ in pool)
   async with Session() as lock:
    tx=await lock.begin();await lock.execute(text('LOCK TABLE timbangan_muatan IN ACCESS EXCLUSIVE MODE'))
    try:
     started=time.monotonic();locked=await reader._KLIEN.get('/api/v1/detail-pengiriman',headers=signed());lock_elapsed=time.monotonic()-started
     assert locked.status_code==503 and lock_elapsed<2.8,(locked.status_code,lock_elapsed)
    finally:await tx.rollback()
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json()['state']=='detail'
   reader._PROSES.kill();await reader._PROSES.wait()
   gone=(await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).json();assert gone['state']=='native' and gone['ticket'] is None
   await reader.tutup();await reader.mulai()
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).headers['x-teraflow-detail-reader']=='laravel-rust'
   foreign=99 if COMPANY==41 else 1
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':foreign})).status_code==404
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid},headers={'X-TeraFlow-Scope':'foreign'})).status_code==409
   token=security._token.buat_token(security._kunci(),akun_id=11,versi=1,umur_detik=3600,ekstra={'b':1,'company_id':42 if COMPANY==41 else 41,'ruang_id':f"00000000-0000-4000-8000-{42 if COMPANY==41 else 41:012}"})
   c.cookies.set(security.NAMA_COOKIE,token)
   assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).status_code==401
   c.cookies.clear();assert (await c.get('/timbangan/api/v1/detail-pengiriman',params={'id':tid})).status_code==401
  if os.environ.get('FIXTURE_BROWSER')=='1':
   from browser_fixture import run
   await run(app,security,tid,COMPANY)
  if os.environ.get('UJI_SHIP_IMAGES')=='1':
   from image_suite import run_images
   await run_images(ROOT,security,tid,COMPANY)
  after=await fingerprint()
  assert set(before)==set(after), "Fixture table set changed"
  changed=[k for k in before if before[k]!=after[k]]
  telemetry={}
  if os.environ.get('UJI_SHIP_IMAGES')=='1' and COMPANY==41:
   # Real image startup emits its normal heartbeat. The one intentional
   # anonymous GET below emits one 401 usage event. Neither is a business
   # journal. Keep every other fingerprint and validate these exact writes.
   assert set(changed)=={'hmu_monitoring_sources','hmu_usage_events'},changed
   async with Session() as db:
    sources=[dict(x) for x in (await db.execute(text('SELECT company_id,aplikasi,versi FROM hmu_monitoring_sources'))).mappings()]
    events=[dict(x) for x in (await db.execute(text('SELECT company_id,aplikasi,jenis_akun,akun_id,user_id,peran,warehouse_id,jenis,kode,metode FROM hmu_usage_events'))).mappings()]
   assert len(sources)==1 and sources[0]['company_id']==COMPANY and sources[0]['aplikasi']=='teraflow' and sources[0]['versi']=='',sources
   assert events==[dict(company_id=COMPANY,aplikasi='teraflow',jenis_akun='anonim',akun_id=0,user_id=None,peran='',warehouse_id=None,jenis='respons_web',kode='401',metode='GET')],events
   telemetry=dict(normal_startup_heartbeat=sources,intentional_anonymous_401=events)
  else:assert changed==[],changed
  assert all(before[k]==after[k] for k in before if k not in ({'hmu_monitoring_sources','hmu_usage_events'} if telemetry else set())),changed

  (ROOT/f'entry-{COMPANY}.json').write_text(json.dumps(dict(company=COMPANY,ticket=tid,cases=results,foreign_ticket_404=True,foreign_session_401=True,stale_scope_409=True,business_fingerprint_unchanged=True,all_table_fingerprint_unchanged=(before==after),validated_technical_monitoring=telemetry,provider_revocation_no_fallback=True,unknown_preserved=True,real_http_timeout=True,retry_recovered=True,shared_session_revocation=True,native_api_compatibility=True,unsupported_fallback=5,corrupt_fallback=True,same_name_distinct_customer=True,private_signed_scope=True,feature_off_recovered=True,concurrent_reads=6,rust_pool=pool,lock_timeout_seconds=lock_elapsed,reader_restart_recovered=True,production=False),indent=2))
 finally:
  await reader.tutup()
  if process and process.returncode is None:process.terminate();await process.wait()
  if log:log.close()
  await engine.dispose()
asyncio.run(main())
