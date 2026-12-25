import os,sys,asyncio,json,uuid,re,copy,hashlib
from pathlib import Path
from datetime import timedelta
import httpx
from fastapi import FastAPI
from sqlalchemy import text,select,func
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from app import database,models
from app.models import Supplier
from hmu_core import User,Warehouse,LokasiPabrik,PenempatanGudang,Perusahaan,KeanggotaanPerusahaan,ProdukAplikasiPerusahaan,AksesProdukAnggota
from hmu_identitas.model import Akun as SharedAccount
from hmu_identitas.ruang_data import pasang_pagar
from app.timbangan import service,security,riwayat_rust as rr
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganMuatan,TimbanganKiriman,TimbanganAudit
from app.timbangan.db import sekarang
from app.timbangan.web import pasang
C=int(os.environ['HMU_COMPANY_ID']);OUT=Path(os.environ['SAVE_OUT'])
engine=create_async_engine(os.environ['DATABASE_URL']);Session=async_sessionmaker(engine,expire_on_commit=False);database.SessionLocal=Session
app=FastAPI();pasang(app);results=[]
async def seed():
 async with engine.begin()as c:
  assert os.environ.get('CANONICAL_SAVE_SCHEMA')=='1'
  versions=list(await c.scalars(text('SELECT version_num FROM alembic_version_timbangan')))
  assert versions==['0055_pemakaian_padiflow']
 async with Session()as db:
  db.add(Perusahaan(id=C,kode='FIX'+str(C),nama='Perusahaan sintetis',aktif=True));db.add(Warehouse(id=1,nama_gudang='Gudang sintetis',kode_fungsi='g1',aktif=True));await db.flush()
  db.add(LokasiPabrik(id=1,company_id=C,kode='uji',nama='Lokasi sintetis'));await db.flush();db.add(PenempatanGudang(warehouse_id=1,company_id=C,lokasi_pabrik_id=1));await db.flush()
  await db.execute(text('INSERT INTO setelan_pabrik VALUES(:k,:v)'),{'k':'ruang_data_perusahaan','v':json.dumps(dict(company_id=C,ruang_id=os.environ['HMU_RUANG_DATA'],sesi_lama_sampai=0))})
  for i,role in [(1,'operator'),(2,'admin')]:
   db.add(User(id=i,nama='Operator sintetis '+str(i),role=role,default_warehouse_id=1,status='aktif'));await db.flush()
   db.add(SharedAccount(id=10+i,user_id=i,username='uji'+str(i),password_hash='not-a-login',status='aktif',token_version=1));await db.flush()
   db.add(TimbanganAkun(id=100+i,akun_id=10+i,user_id=i,username='uji'+str(i),nama='Operator sintetis '+str(i),role='PETUGAS'if i==1 else'ADMIN',status='aktif',perangkat_kode='P'+str(i),token_version=1))
   db.add(KeanggotaanPerusahaan(company_id=C,user_id=i,peran=role,aktif=True))
  db.add(ProdukAplikasiPerusahaan(company_id=C,produk='teraflow',aktif=True,warisan=False));await db.flush()
  for i,role in [(1,'operator'),(2,'admin')]:db.add(AksesProdukAnggota(company_id=C,user_id=i,produk='teraflow',peran=role,aktif=True))
  db.add(Supplier(id=1,nama_supplier='Pemasok sintetis',kledo_contact_id=991));await service.pastikan_jenis(db);await db.commit()
 pasang_pagar(engine,wajib=True)
async def ticket(**changes):
 async with Session()as db:
  a=await db.get(TimbanganAkun,101)
  t=await service.simpan_timbang_pertama(db,akun=a,data=service.InputTimbang(kunci=str(uuid.uuid4()),arah='MASUK',jenis_kode='GABAH_BASAH',berat_kg=15000,nomor_polisi='W 123 UJ',supplier_id=1,nama_sopir='Sopir sintetis',muatan=[service.InputMuatan(jenis_kode='GABAH_BASAH',jumlah_karung=200,tara_per_karung_kg=.25,berat_acuan_kg=9900)]))
  t.timbang1_waktu-=timedelta(minutes=10)
  for k,v in changes.items():setattr(t,k,v)
  await db.commit();return t.id
async def payload(c,id,**changes):
 r=await c.get(f'/timbangan/tiket/{id}?mode=native');assert r.status_code==200,r.text[:200]
 key=re.search(r'name="kunci" value="([a-f0-9-]{36})"',r.text).group(1)
 p=dict(kunci=key,berat_kg='5000',jumlah_karung='200',tara_per_karung_kg='0.2500',berat_acuan_kg='9900',nomor_acuan='NOTA-SINTETIS',waktu='',catatan='Bukti sintetis',aksi='selesai');p.update(changes);return p
async def post(c,id,p,**headers):
 return await c.post(f'/timbangan/tiket/{id}',data=p,headers={'x-timbangan-kiriman':p['kunci'],'x-timbangan-akun':'101',**headers})
async def snapshot(id):
 async with Session()as db:
  t=await db.get(TimbanganTransaksi,id)
  data={k:str(getattr(t,k)) for k in ['timbang1_kg','timbang2_kg','tanggal','tara_lain_kg','berat_bermuatan_kg','berat_kosong_kg','netto_timbangan_kg','jumlah_karung','total_tara_kg','berat_barang_kg','berat_acuan_kg','selisih_kg','selisih_persen','batas_bawah_kg','batas_atas_kg','status_kontrol','keterangan','status_tiket','status_transaksi','catatan','jumlah_revisi']}
  data['cargo']=[{k:str(getattr(m,k)) for k in service.InputMuatan.__dataclass_fields__} for m in t.muatan]
  data['audits']=list(await db.scalars(text('SELECT aksi FROM timbangan_audit WHERE entitas_id=:code AND entitas=\'transaksi\' ORDER BY id'),{'code':t.kode}))
  data['checks']=await db.scalar(text('SELECT count(*) FROM timbangan_pemeriksaan WHERE transaksi_id=:id'),{'id':id})
  proc=json.loads(await db.scalar(text("SELECT row_to_json(p)::text FROM proses_terpadu p WHERE aplikasi='timbangan' AND id_sumber=:id"),{'id':str(id)}))
  data['process']={k:v for k,v in proc.items() if k not in ('id','id_sumber','kode','created_at','updated_at','waktu_mulai','waktu_selesai')}
  for k in ('timbang1_waktu','timbang2_waktu'):data['process']['metadata_domain'].pop(k,None)
  return data
async def untouched_tables():
 allowed={'timbangan_transaksi','timbangan_muatan','timbangan_audit','timbangan_pemeriksaan','proses_terpadu','timbangan_kiriman'}
 out={}
 async with engine.connect()as c:
  for name in await c.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")):
   if name in allowed:continue
   assert name.replace('_','').isalnum()
   out[name]=list((await c.execute(text("SELECT count(*),md5(coalesce(string_agg(md5(row_to_json(x)::text),'' ORDER BY md5(row_to_json(x)::text)),'')) FROM \""+name+"\" x"))).one())
 return out
async def ticket_race():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
  c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
  id=await ticket();a=await payload(c,id,berat_kg='5000');b=await payload(c,id,berat_kg='5010')
  replies=await asyncio.gather(post(c,id,a),post(c,id,b));codes=sorted(r.status_code for r in replies)
  assert codes in ([200,409],[200,422]),[(r.status_code,r.text)for r in replies]
  saved=await snapshot(id);assert saved['audits'].count('SIMPAN_TIMBANG_2')==1 and saved['timbang2_kg']in ('5000.0','5010.0')
  results.append(dict(case='two-keys-one-ticket-concurrent',statuses=codes,one_audit=True,same_ticket=True))
async def plain_html(browser,origin):
 from playwright.async_api import expect
 os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='0'
 id=await ticket();ctx=await browser.new_context(viewport={'width':390,'height':844},java_script_enabled=False,reduced_motion='reduce')
 await ctx.add_cookies([dict(name=security.NAMA_COOKIE,value=security.buat_token_bersama(11,versi=1),url=origin)])
 page=await ctx.new_page();original=rr._KLIEN.post
 try:
  await page.goto(origin+f'/timbangan/tiket/{id}?mode=native');await page.locator('[name="berat_kg"]').fill('5000')
  key=await page.locator('[name="kunci"]').input_value()
  async def lost(*a,**kw):
   r=await original(*a,**kw);assert r.status_code==200,r.text
   raise httpx.ReadTimeout('synthetic plain browser ACK lost')
  rr._KLIEN.post=lost
  async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:await page.locator('button[value="selesai"]').click()
  r=await pending.value;assert r.status==503
  await expect(page.get_by_role('button',name='Coba lagi kiriman yang sama')).to_be_visible()
  assert await page.locator('[name="kunci"]').input_value()==key
  await page.screenshot(path=str(OUT/f'{C}-plain-ambiguous.png'),full_page=True)
  rr._KLIEN.post=original
  await page.get_by_role('button',name='Coba lagi kiriman yang sama').click();await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**')
  saved=await snapshot(id);assert saved['audits'].count('SIMPAN_TIMBANG_2')==1
  results.append(dict(case='plain-browser-ambiguous-retry',javascript=False,initial_http=503,same_key=True,detail=True,one_audit=True))
 finally:rr._KLIEN.post=original;await ctx.close()
async def main():
 try:
  await seed()
  for _ in range(600):
   if Path(os.environ['TERAFLOW_RUST_BIN']).is_file():break
   await asyncio.sleep(.5)
  await rr.mulai();assert rr._PROSES and rr._PROSES.returncode is None
  assert rr._KEMAMPUAN.get('second_regular_save_v1')is True
  if os.getenv('SAVE_PHASE')=='edge':
   await ticket_race();await browser_flow()
   (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False),indent=2));return
  if os.getenv('SAVE_PHASE')=='browser':
   await browser_flow()
   (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False),indent=2));return
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False)as c:
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1))
   # Same canonical values, Native vs Rust: normal, inspection, decimal DB boundaries.
   for opts in [{},{'berat_acuan_kg':'11000'},{'tara_per_karung_kg':'0.12345','berat_acuan_kg':'9940.1235','jumlah_karung':'201'},{'berat_kg':'5000.0005'}]:
    left,right=await ticket(),await ticket();p=await payload(c,left,**opts);q=await payload(c,right,**opts)
    os.environ['TERAFLOW_RUST_SIMPAN_KEDUA']='0';a=await post(c,left,p);assert a.status_code==200,a.text
    os.environ['TERAFLOW_RUST_SIMPAN_KEDUA']='1';b=await post(c,right,q);assert b.status_code==200 and b.headers.get('x-teraflow-second-writer')=='laravel-rust',(b.status_code,b.text)
    x,y=await snapshot(left),await snapshot(right);assert x==y,(opts,x,y)
    results.append(dict(case='native-rust-parity',input=opts,exact_snapshot_equal=True,checks=y['checks']))
   when=sekarang().replace(hour=0,minute=5,second=0,microsecond=0)
   first=(when-timedelta(days=1)).replace(hour=23,minute=50)
   left,right=await ticket(timbang1_waktu=first),await ticket(timbang1_waktu=first)
   a=await payload(c,left,waktu=when.strftime('%Y-%m-%dT%H:%M'));b=await payload(c,right,waktu=when.strftime('%Y-%m-%dT%H:%M'))
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA']='0';assert (await post(c,left,a)).status_code==200
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA']='1';r=await post(c,right,b);assert r.status_code==200,r.text
   async with Session()as db:
    a,b=await db.get(TimbanganTransaksi,left),await db.get(TimbanganTransaksi,right)
    assert a.timbang1_waktu==b.timbang1_waktu and a.timbang2_waktu==b.timbang2_waktu and a.tanggal==b.tanggal==when.date()
   results.append(dict(case='midnight-physical-times',first_unchanged=True,operator_time_equal=True,second_date=True))
   id=await ticket();p=await payload(c,id)
   both=await asyncio.gather(*(post(c,id,p)for _ in range(4)));assert all(r.status_code==200 for r in both),[(r.status_code,r.text)for r in both]
   assert all(r.json()==both[0].json()for r in both)
   before=await snapshot(id);assert before['audits'].count('SIMPAN_TIMBANG_2')==1
   conflict=await post(c,id,{**p,'berat_kg':'5010'});assert conflict.status_code==409 and await snapshot(id)==before
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA']='0';old=await post(c,id,p);assert old.status_code==200 and old.json()==both[0].json() and await snapshot(id)==before
   os.environ['TERAFLOW_RUST_SIMPAN_KEDUA']='1'
   results.append(dict(case='parallel-retry-conflict-and-flag-rollback',parallel=4,audits=1,replay_identical=True))
   rollback_file=ROOT/'tools'/f'rollback-{C}.json'
   rollback_file.write_text(json.dumps(dict(id=id,payload=p,answer=both[0].json())))
   try:
    child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(rollback_file)})
    assert await child.wait()==0
   finally:rollback_file.unlink(missing_ok=True)
   assert await snapshot(id)==before
   results.append(dict(case='exact-66-native-rollback',commit='37b03534cc283ef68894d3a3e76fbb8efac05997',same_receipt=True,no_schema_downgrade=True,no_extra_audit=True))
   # New coordinator paired with an older sidecar selects Native BEFORE POST.
   original_binary=os.environ['TERAFLOW_RUST_BIN']
   await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/native66-reader')
   try:
    await rr.mulai();assert rr._PROSES and rr._PROSES.returncode is None and not rr._KEMAMPUAN
    small=await ticket();body=await payload(c,small);r=await post(c,small,body);assert r.status_code==200 and r.headers.get('x-teraflow-second-writer')is None,r.text
   finally:
    await rr.tutup();os.environ['TERAFLOW_RUST_BIN']=original_binary;await rr.mulai()
   results.append(dict(case='old-sidecar-capability',native_before_dispatch=True,actual_binary=True,old_commit='37b03534cc283ef68894d3a3e76fbb8efac05997'))
   # Lost acknowledgement after a real Rust commit: no Native fallback; exact replay.
   id=await ticket();p=await payload(c,id);original=rr._KLIEN.post
   async def lost(*a,**kw):
    response=await original(*a,**kw);assert response.status_code==200,response.text
    raise httpx.ReadTimeout('synthetic lost acknowledgement')
   rr._KLIEN.post=lost
   try:r=await post(c,id,p);assert r.status_code==503,r.text
   finally:rr._KLIEN.post=original
   before=await snapshot(id);assert before['audits'].count('SIMPAN_TIMBANG_2')==1
   r=await post(c,id,p);assert r.status_code==200 and r.json()['tersimpan'] and await snapshot(id)==before
   results.append(dict(case='commit-ack-lost',initial_http=503,replay_http=200,audits=1))
   # Stale plan while POST begins must roll back every write including reservation.
   id=await ticket();p=await payload(c,id);original=rr._KLIEN.post
   async def stale(*a,**kw):
    async with Session()as db:await db.execute(text('UPDATE timbangan_transaksi SET catatan=\'perubahan sintetis\',updated_at=now() WHERE id=:id'),{'id':id});await db.commit()
    return await original(*a,**kw)
   rr._KLIEN.post=stale
   try:r=await post(c,id,p);assert r.status_code==409,r.text
   finally:rr._KLIEN.post=original
   async with Session()as db:
    t=await db.get(TimbanganTransaksi,id);assert t.timbang2_kg is None and t.catatan=='perubahan sintetis';assert await db.get(TimbanganKiriman,p['kunci'])is None
   results.append(dict(case='stale-plan',http=409,receipt_rolled_back=True))
   # A database failure after the ticket UPDATE must roll back the entire unit.
   id=await ticket();p=await payload(c,id);before=await snapshot(id)
   async with Session()as db:
    code=await db.scalar(text('SELECT kode FROM timbangan_transaksi WHERE id=:id'),{'id':id})
    await db.execute(text("CREATE FUNCTION fixture_fail_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.entitas_id='"+code+"' AND NEW.aksi='SIMPAN_TIMBANG_2' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"))
    await db.execute(text('CREATE TRIGGER fixture_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_fail_audit()'));await db.commit()
   r=await post(c,id,p);assert r.status_code==503 and await snapshot(id)==before,r.text
   async with Session()as db:
    assert await db.get(TimbanganKiriman,p['kunci'])is None
    await db.execute(text('DROP TRIGGER fixture_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_fail_audit()'));await db.commit()
   r=await post(c,id,p);assert r.status_code==200,r.text
   results.append(dict(case='failure-after-update',all_changes_rolled_back=True,same_key_retry=True))
   # Changed privileges between preparation and write are rejected by Rust.
   id=await ticket();p=await payload(c,id);before=await snapshot(id);original=rr._KLIEN.post
   async def revoked(*a,**kw):
    async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
    return await original(*a,**kw)
   rr._KLIEN.post=revoked
   try:r=await post(c,id,p);assert r.status_code==403 and await snapshot(id)==before,r.text
   finally:
    rr._KLIEN.post=original
    async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
   results.append(dict(case='access-revoked-after-plan',http=403,no_write=True))
   # Plain HTML also retains its exact key after an ambiguous acknowledgement.
   id=await ticket();p=await payload(c,id);original=rr._KLIEN.post
   async def lost_plain(*a,**kw):
    response=await original(*a,**kw);assert response.status_code==200,response.text
    raise httpx.ReadTimeout('synthetic plain ACK lost')
   rr._KLIEN.post=lost_plain
   try:r=await c.post(f'/timbangan/tiket/{id}',data=p);assert r.status_code==503 and p['kunci']in r.text and 'Coba lagi kiriman yang sama'in r.text,r.text[:100]
   finally:rr._KLIEN.post=original
   before=await snapshot(id);r=await c.post(f'/timbangan/tiket/{id}',data=p);assert r.status_code==303 and await snapshot(id)==before
   results.append(dict(case='plain-html-ack-lost',same_key_retained=True,one_audit=True))
   id=await ticket();p=await payload(c,id);guard=await untouched_tables()
   async with Session()as db:count=await db.scalar(select(func.count()).select_from(TimbanganTransaksi))
   r=await post(c,id,p);assert r.status_code==200,r.text
   assert await untouched_tables()==guard
   async with Session()as db:assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==count
   results.append(dict(case='no-extra-ticket-stock-or-master-write',unchanged_tables=len(guard),same_ticket_count=True))
   id=await ticket();p=await payload(c,id);before=await snapshot(id);original=rr._KLIEN.post
   async def foreign_plan(*args,**kw):
    import base64,hmac
    headers=dict(kw['headers']);raw=headers['x-riwayat-proof'];claim=json.loads(base64.urlsafe_b64decode(raw+'='*((-len(raw))%4)));claim['company_id']=83-C
    raw=base64.urlsafe_b64encode(json.dumps(claim,separators=(',',':')).encode()).decode().rstrip('=')
    headers['x-riwayat-proof']=raw;headers['x-riwayat-signature']=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');kw['headers']=headers
    return await original(*args,**kw)
   rr._KLIEN.post=foreign_plan
   try:r=await post(c,id,p);assert r.status_code==403 and await snapshot(id)==before,r.text
   finally:rr._KLIEN.post=original
   results.append(dict(case='rust-foreign-company-valid-plan',http=403,no_write=True))
   nonce=(await rr._KLIEN.get('/api/readiness')).json()['instance']
   probes=await asyncio.gather(*(rr._KLIEN.get('/api/v1/acuan/readiness',headers={'x-reader-instance':nonce})for _ in range(4)))
   assert all(r.status_code==200 and r.json()['read_only']is True for r in probes)
   async with engine.connect()as db:
    pool=(await db.execute(text("SELECT count(*),count(*) FILTER(WHERE state='idle in transaction') FROM pg_stat_activity WHERE datname=current_database() AND application_name='teraflow-riwayat-laravel-rust'"))).one()
   assert pool[0]<=2 and pool[1]==0,pool
   results.append(dict(case='reader-pool-after-write',read_only=True,connections=pool[0],idle_transaction=pool[1]))
   # Foreign company cookie is rejected by the real session gate before a write.
   id=await ticket();p=await payload(c,id);before=await snapshot(id)
   foreign=security._token.buat_token(security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
   c.cookies.set(security.NAMA_COOKIE,foreign);r=await post(c,id,p);assert r.status_code in(303,401),r.text;assert await snapshot(id)==before
   c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(11,versi=1));results.append(dict(case='foreign-company',no_write=True))
   # No ready process -> Native selected before dispatch, never after a POST.
   await rr.tutup();id=await ticket();p=await payload(c,id);r=await post(c,id,p);assert r.status_code==200,r.text
   await rr.mulai();results.append(dict(case='unavailable-before-dispatch',native_safe=True))
   (OUT/f'transactions-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False),indent=2))
   if os.getenv('SAVE_PHASE')!='transactions':await browser_flow()
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,production=False,physical_scale=False),indent=2))
 finally:
  await rr.tutup();await engine.dispose()
async def browser_flow():
 import socket,uvicorn
 from playwright.async_api import async_playwright,expect
 sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False)
 origin='http://127.0.0.1:'+str(sock.getsockname()[1])
 server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off',timeout_graceful_shutdown=3));task=asyncio.create_task(server.serve(sockets=[sock]))
 while not server.started:await asyncio.sleep(.02)
 browser_results=[]
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
   if os.getenv('SAVE_PHASE')=='edge':
    await plain_html(browser,origin);await browser.close();return
   for mode,width in [('native',390),('react',390),('native',1280),('react',1280)]:
    os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'if mode=='react'else'0'
    id=await ticket();path=f'/timbangan/tiket/{id}'
    ctx=await browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce')
    await ctx.add_cookies([dict(name=security.NAMA_COOKIE,value=security.buat_token_bersama(11,versi=1),url=origin)])
    await ctx.route('https://fonts.googleapis.com/**',lambda r:r.abort());await ctx.route('https://fonts.gstatic.com/**',lambda r:r.abort())
    page=await ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     await page.goto(origin+'/timbangan/tiket')
     await page.locator(f'a[href="{path}"]').first.click()
     await expect(page.locator('button[value="selesai"]')).to_be_enabled()
     await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
     await page.locator('[name="berat_kg"]').fill('5.000')
     await page.locator('[name="jumlah_karung"]').fill('200')
     await page.locator('[name="tara_per_karung_kg"]').fill('0,25')
     if not await page.locator('[name="berat_acuan_kg"]').is_visible():
      await page.locator('details').filter(has=page.locator('[name="berat_acuan_kg"]')).locator('summary').click()
     await page.locator('[name="berat_acuan_kg"]').fill('9.900')
     await page.locator('[name="nomor_acuan"]').fill('NOTA-UI-SINTETIS')
     if mode=='react':await expect(page.locator('[data-fw-hasil]')).to_contain_text('9.950')
     key=await page.locator('[name="kunci"]').input_value()
     async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+path)as pending:
      await page.locator('button[value="selesai"]').click()
     response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust',(response.status,await response.text())
     await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'**')
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-saved.png'),full_page=True)
     assert f'/transaksi/{id}'in page.url
     await expect(page.locator('body')).to_contain_text('9.950')
     await page.goto(origin+'/timbangan/transaksi')
     await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-history.png'),full_page=True)
     snap=await snapshot(id);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1 and snap['timbang1_kg']=='15000.0'
     assert not errors,errors
     browser_results.append(dict(mode=mode,width=width,entry='Tiket Aktif',save_http=200,writer='laravel-rust',detail=True,one_history_ticket=True,same_key=key,one_audit=True))
    except Exception:
     await page.screenshot(path=str(OUT/f'{C}-{mode}-{width}-failure.png'),full_page=True)
     (OUT/f'{C}-{mode}-{width}-failure.html').write_text(await page.content())
     raise
    finally:await ctx.close()
   # Existing Native queue: offline submission then online replay keeps one key.
   os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1'
   id=await ticket();ctx=await browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
   await ctx.add_cookies([dict(name=security.NAMA_COOKIE,value=security.buat_token_bersama(11,versi=1),url=origin)])
   page=await ctx.new_page()
   try:
    await page.goto(origin+f'/timbangan/tiket/{id}');await expect(page.locator('button[value="selesai"]')).to_be_enabled()
    await page.locator('[name="berat_kg"]').fill('5.000')
    key=await page.locator('[name="kunci"]').input_value()
    await ctx.set_offline(True);await page.locator('button[value="selesai"]').click()
    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
    async with Session()as db:assert (await db.get(TimbanganTransaksi,id)).timbang2_kg is None
    async with page.expect_response(lambda r:r.request.method=='POST'and r.url==origin+f'/timbangan/tiket/{id}')as pending:
     await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
    response=await pending.value;assert response.status==200 and response.headers.get('x-teraflow-second-writer')=='laravel-rust'
    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
    rows=await page.evaluate('window.timbanganLuring.antrean()');assert rows[0]['kunci']==key
    snap=await snapshot(id);assert snap['audits'].count('SIMPAN_TIMBANG_2')==1
    browser_results.append(dict(mode='react-offline-online',width=390,same_key=True,one_audit=True,queue_confirmed=True))
   finally:await ctx.close()
   await browser.close()
  results.append(dict(case='browser-entry',engine='Chromium',profiles=browser_results,physical_scale=False))
 finally:
  server.should_exit=True;await task;sock.close()
if __name__=='__main__':asyncio.run(main())
