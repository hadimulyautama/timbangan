"""Owned synthetic Bebas gate. No production URLs, credentials or transactions."""
import asyncio,base64,hashlib,hmac,json,os,socket,subprocess,sys,time
from pathlib import Path
from datetime import timedelta
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[2]
SECRET='synthetic-second-bebas-reader-only'
ROOM='00000000-0000-0000-0000-000000000101'
CHECKS=[]
def record(name):CHECKS.append(name)
def port():
 with socket.socket()as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def proof(ident,company=101,room=ROOM,version=1):
 d=dict(company_id=company,ruang_id=room,actor=1,role='PETUGAS',exp=int(time.time())+2,path='/timbangan/api/v1/timbang-kedua',contract=1,params=dict(id=ident,actor=dict(id=1,role='PETUGAS',token_version=version)))
 raw=base64.urlsafe_b64encode(json.dumps(d,separators=(',',':')).encode()).decode().rstrip('=');sig=base64.urlsafe_b64encode(hmac.new(SECRET.encode(),raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');return {'x-riwayat-proof':raw,'x-riwayat-signature':sig}
async def main():
 url=os.environ['TF_BEBAS_TEST_URL'];u=urlsplit(url)
 assert u.scheme=='postgresql+asyncpg' and u.hostname=='127.0.0.1' and u.path=='/tf_second_bebas_owned' and u.username=='fixture' and not u.query and not u.fragment
 local=os.getenv('TF_BEBAS_SQL_ONLY')=='1'
 os.environ.update(DATABASE_URL=url,HMU_COMPANY_ID='101',HMU_RUANG_DATA=ROOM,PRODUKSI_API_URL='',PRODUKSI_API_TOKEN='',TERAFLOW_REACT_OPERATOR='1',TERAFLOW_REACT_TIMBANG_KEDUA='1',TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS='1',TERAFLOW_REACT_TIMBANG_KEDUA_JASA='1',TERAFLOW_RUST_TIMBANG_KEDUA='1',TERAFLOW_RUST_TIMBANG_KEDUA_BEBAS='1',TERAFLOW_RUST_RIWAYAT='1',TIMBANGAN_SECRET_KEY='synthetic-bebas-session-only',SECRET_KEY='synthetic-bebas-session-only')
 from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
 from sqlalchemy import text,select,func
 from app import database,models
 from app.database import Base
 from app.models import Supplier,Pelanggan
 from hmu_core import Perusahaan,ProdukAplikasiPerusahaan
 from app.timbangan import service,riwayat_rust as rr
 from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganKiriman
 from app.timbangan.security import hash_sandi
 from app.timbangan.timbang_kedua.persistence.dao import decode
 from app.timbangan.timbang_kedua.business.native_context import build
 from app.timbangan.timbang_kedua.business.services import project
 from starlette.requests import Request
 engine=create_async_engine(url,pool_size=2,max_overflow=0);Session=async_sessionmaker(engine,expire_on_commit=False);database.SessionLocal=Session
 initialized=False;rust=None;reader=None;server=None;task=None;browser=None
 receipt=dict(synthetic=True,production=False,mode='local-sql' if local else 'official-rust-browser',browser_profile='tests/timbangan/profil_browser.py; reduced_motion=reduce',checks=CHECKS,cleanup=False)
 try:
  async with engine.begin()as c:
   assert (await c.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"))).scalar()==0,'Fixture database must be empty'
   await c.run_sync(Base.metadata.create_all)
   await c.execute(text('CREATE TABLE alembic_version_timbangan(version_num varchar(64) PRIMARY KEY)'))
   from app.timbangan.skema import _head_dari_berkas
   await c.execute(text('INSERT INTO alembic_version_timbangan VALUES (:v)'),dict(v=_head_dari_berkas()))
   await c.execute(text('CREATE TABLE setelan_pabrik(kunci varchar(120) PRIMARY KEY,nilai text NOT NULL)'))
   await c.execute(text("INSERT INTO setelan_pabrik VALUES ('ruang_data_perusahaan',:v)"),dict(v=json.dumps(dict(company_id=101,ruang_id=ROOM))))
  initialized=True
  from hmu_identitas.ruang_data import pasang_pagar
  pasang_pagar(engine)
  async with Session()as db:
   db.add(Perusahaan(id=101,kode='BEBAS-SYNTHETIC',nama='Perusahaan sintetis bebas',aktif=True));await db.flush();db.add(ProdukAplikasiPerusahaan(company_id=101,produk='teraflow',aktif=True,warisan=True))
   db.add(TimbanganAkun(id=1,username='fixture-operator',nama='Operator sintetis',role='PETUGAS',token_version=1,status='aktif',password_hash=hash_sandi('fixture-password-only'),perangkat_kode='UJI'))
   db.add(Supplier(id=1,nama_supplier='Pemasok pembanding sintetis',kledo_contact_id=9101));db.add_all([Pelanggan(id=i,nama_pelanggan=f'Pemilik sintetis {i}',kledo_contact_id=9200+i)for i in (1,2)]);await db.commit();await service.pastikan_jenis(db)
   actor=await db.get(TimbanganAkun,1);ids=[]
   for i in range(1,6):
    bebas=i!=5
    t=await service.simpan_timbang_pertama(db,akun=actor,data=service.InputTimbang(kunci=f'bebas-fixture-first-{i}',arah='BEBAS' if bebas else 'MASUK',jenis_kode='BEBAS' if bebas else 'GABAH_BASAH',supplier_id=(1 if i%2 else 2) if bebas else 1,nomor_polisi=f'W {120+i} UJ',nama_sopir='Sopir sintetis',berat_kg=15000,tara_lain_kg=7.5 if bebas else 0,muatan=[service.InputMuatan(jenis_kode='BEBAS' if bebas else 'GABAH_BASAH',jumlah_karung=200,tara_per_karung_kg=.1234 if bebas else 0,berat_acuan_kg=1234,nomor_acuan='ACUAN-HISTORIS')]))
    if i==3:t.pelanggan_id=None;t.pihak_nama='Pemilik manual historis'
    t.timbang1_waktu-=timedelta(minutes=5);await db.commit();ids.append(t.id)
  sql=(ROOT/'backend/src/persistence/dao/timbang_kedua.sql').read_text().replace('$1',':ident')
  async def query(ident):
   async with engine.connect()as c:
    row=(await c.execute(text(sql),dict(ident=ident))).mappings().one_or_none()
    return dict(state='missing',ticket=None) if row is None else dict(state='form',ticket=json.loads(row['ticket'])) if row['supported'] else dict(state='native',ticket=None)
  for ident in ids:
   raw=await query(ident);state,b=decode(raw,ident);assert state=='form'
   async with Session()as db:
    n=await service.ambil_transaksi(db,ident);a=await db.get(TimbanganAkun,1);req=Request(dict(type='http',method='GET',path=f'/timbangan/tiket/{ident}',headers=[],query_string=b''))
    left=project(await build(req,a,db,n),'/timbangan/tiket');right=project(await build(req,a,db,b),'/timbangan/tiket')
    for obj in (left,right):obj.pop('kunci');obj.pop('waktu_label');obj['values'].pop('waktu')
    assert left==right
  record('PostgreSQL projections equal Native for two free owners, historical manual owner and regular inbound; manual tara/reference preserved')
  for field,value in [('status_tiket','SELESAI'),('status_transaksi','VOID'),('cara_timbang','PARTAI'),('supplier_id',1),('jasa',True),('jenis_kode','CUSTOM'),('arah','KELUAR'),('arah','TRANSFER'),('arah','RETUR_MASUK'),('arah','RETUR_KELUAR'),('pengiriman_pk_id',7),('pengiriman_snapshot',{}),('lintasan_transfer',{})]:
   async with Session()as db:
    t=await db.get(TimbanganTransaksi,ids[0]);old=getattr(t,field);setattr(t,field,value);await db.commit()
   assert (await query(ids[0]))==dict(state='native',ticket=None),field
   async with Session()as db:t=await db.get(TimbanganTransaksi,ids[0]);setattr(t,field,old);await db.commit()
  record('PostgreSQL rejects changed status, partai, custody/custom rules and all delivery/transfer directions and links')
  if local:receipt['outcome']='PASS';return receipt
  import httpx,uvicorn
  from fastapi import FastAPI
  from app.timbangan.web import pasang
  from playwright.async_api import async_playwright
  sys.path.insert(0,str(ROOT/'tests/timbangan'))
  from profil_browser import konteks
  rust_port=port();env={**os.environ,'DATABASE_URL':url,'TERAFLOW_RUST_SECRET':SECRET,'TERAFLOW_RUST_INSTANCE':'bebas-fixture','APP_ENV':'production','APP_DEBUG':'false','APP_URL':f'http://127.0.0.1:{rust_port}','APP_KEY':'base64:'+base64.b64encode(hashlib.sha256(b'synthetic-bebas-key').digest()).decode(),'TOKIO_WORKER_THREADS':'2'}
  rust_log=(ROOT/'evidence/rust-fixture.log').open('wb')
  rust=await asyncio.create_subprocess_exec(os.environ['TF_BEBAS_BINARY'],'serve','--host','127.0.0.1','--port',str(rust_port),env=env,stdout=rust_log,stderr=rust_log)
  reader=httpx.AsyncClient(base_url=f'http://127.0.0.1:{rust_port}',trust_env=False,timeout=5)
  for _ in range(100):
   if rust.returncode is not None:raise RuntimeError('Synthetic Rust reader failed startup')
   try:
    r=await reader.get('/api/readiness')
    if r.status_code==200:break
   except httpx.HTTPError:pass
   await asyncio.sleep(.1)
  else:raise RuntimeError('Synthetic Rust readiness timeout')
  for ident in ids:
   r=await reader.get('/api/v1/timbang-kedua',headers=proof(ident));assert r.status_code==200 and r.json()==await query(ident),r.text
  for headers in [proof(ids[0],company=202),proof(ids[0],room='foreign'),proof(ids[0],version=2),{}]:
   r=await reader.get('/api/v1/timbang-kedua',headers=headers);assert r.status_code in (403,503) and 'ticket' not in r.json()
  record('Actual Laravel for Rust reader equals SQL; rejects foreign company/room, stale actor and unsigned reads')
  rr._PROSES=rust;rr._KLIEN=reader;rr._KUNCI=SECRET.encode()
  app=FastAPI();pasang(app);web_port=port();server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=web_port,log_level='error'));task=asyncio.create_task(server.serve());origin=f'http://127.0.0.1:{web_port}'
  while not server.started:await asyncio.sleep(.05)
  async with httpx.AsyncClient(base_url=origin,follow_redirects=True,trust_env=False)as http:
   r=await http.post('/timbangan/masuk',data=dict(username='fixture-operator',sandi='fixture-password-only',perangkat='UJI',tujuan=''));assert r.status_code==200
   for ident in ids[:2]:
    r=await http.get(f'/timbangan/api/v1/timbang-kedua/{ident}?pelanggan_id=9999');assert r.status_code==200 and r.headers['x-teraflow-form-reader']=='laravel-rust-second/native-policy';assert r.json()['formulir']['pihak']==f'Pemilik sintetis {1 if ident==ids[0] else 2}'
   os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='0'
   d=(await http.get(f'/timbangan/api/v1/timbang-kedua/{ids[0]}')).json();assert d['formulir']is None and 'mode=native' in d['redirect']
   assert (await http.get(f'/timbangan/api/v1/timbang-kedua/{ids[4]}')).json()['formulir']['arah']=='MASUK'
   os.environ['TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS']='1';os.environ['TERAFLOW_RUST_TIMBANG_KEDUA_BEBAS']='0'
   r=await http.get(f'/timbangan/api/v1/timbang-kedua/{ids[0]}');assert r.headers['x-teraflow-form-reader']=='native'
   os.environ['TERAFLOW_RUST_TIMBANG_KEDUA_BEBAS']='1'
   record('Authenticated HTTP uses real Rust, stored customer; Bebas flags fall back independently and regular scope remains available')
   async with async_playwright()as pw:
    browser=await pw.chromium.launch()
    for index,width in enumerate((390,1280)):
     ident=ids[index];name=f'Pemilik sintetis {index+1}';ctx=await browser.new_context(**konteks(pw,width,900));await ctx.add_cookies([dict(name=k,value=v,url=origin)for k,v in http.cookies.items()]);page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     try:
      await page.goto(origin+'/timbangan/tiket?tab=truk&kegiatan=BEBAS')
      link=page.locator(f'#ticket-{ident}')
      await link.click();await page.get_by_text(name,exact=True).wait_for();assert 'Jasa timbang bebas' in await page.locator('.tk-context').inner_text()
      await page.wait_for_function('window.timbanganLuring?.siap()&&!document.querySelector(".fw-form").inert')
      assert await page.get_by_text('Nota supplier',exact=True).count()==0
      assert await page.locator('[name=berat_acuan_kg],[name=nomor_acuan]').count()==0
      assert await page.locator('[name=tara_per_karung_kg]').input_value()=='0.1234'
      assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
      f=page.locator('.fw-form');key=await f.locator('[name=kunci]').input_value()
      await f.locator('[name=tara_per_karung_kg]').fill('0.250');await f.locator('[name=berat_kg]').fill('5000');from app.timbangan.format import kg
      await page.locator('.fw-preview-row--total').get_by_text(kg(9942.5),exact=True).wait_for()
      if width==390:
       await ctx.set_offline(True);await f.locator('button[value=selesai]').click();await page.wait_for_function('async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==="menunggu";}')
       async with Session()as db:assert (await db.get(TimbanganTransaksi,ident)).timbang2_kg is None
       await ctx.set_offline(False)
       await page.wait_for_function('async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==="terkirim";}')
       await page.locator('[data-status-draf]').get_by_role('link',name='Buka hasil',exact=True).click()
      else:await f.locator('button[value=selesai]').click()
      await page.wait_for_url(f'**/timbangan/transaksi/{ident}*');assert name in await page.locator('main').inner_text()
      async with Session()as db:
       t=await db.get(TimbanganTransaksi,ident);assert t.arah=='BEBAS' and not t.jasa and t.pelanggan_id==index+1 and t.supplier_id is None and t.status_tiket=='SELESAI' and float(t.berat_barang_kg)==9942.5
       assert t.muatan[0].nomor_acuan=='ACUAN-HISTORIS' and float(t.muatan[0].berat_acuan_kg)==1234 and float(t.tara_lain_kg)==7.5
       assert await db.scalar(select(func.count()).select_from(TimbanganKiriman).where(TimbanganKiriman.kunci==key))==1
      assert not errors,errors
      record(f'Chromium {width}: real Tiket Aktif -> Bebas React -> canonical preview -> Native {"offline recovery" if width==390 else "Save"} -> Detail, customer and key preserved')
     finally:await ctx.close()
    await browser.close();browser=None
   async with Session()as db:a=await db.get(TimbanganAkun,1);a.token_version=2;await db.commit()
   r=await http.get(f'/timbangan/api/v1/timbang-kedua/{ids[2]}');assert r.status_code==401 and r.json()['code']=='SESSION_EXPIRED';record('Revoked session blocked by backend before form serialization')
  receipt['outcome']='PASS';return receipt
 finally:
  if browser:await browser.close()
  if server:server.should_exit=True
  if task:await task
  rr._PROSES=rr._KLIEN=rr._KUNCI=None
  if reader:await reader.aclose()
  if rust and rust.returncode is None:
   rust.terminate()
   try:await asyncio.wait_for(rust.wait(),10)
   except asyncio.TimeoutError:rust.kill();await rust.wait()
  if initialized:
   async with engine.begin()as c:
    await c.execute(text('DROP SCHEMA public CASCADE'));await c.execute(text('CREATE SCHEMA public'))
    assert (await c.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'"))).scalar()==0
   receipt['cleanup']=True
  await engine.dispose();out=ROOT/'evidence/bebas-gate-receipt.json';out.write_text(json.dumps(receipt,indent=2));print('BEBAS_GATE_RECEIPT '+json.dumps(receipt,separators=(',',':')))
if __name__=='__main__':asyncio.run(main())
