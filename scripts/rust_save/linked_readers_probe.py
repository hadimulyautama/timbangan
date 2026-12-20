"""Test-only exact110 oracle, no-shadow checks, role/fallback and performance."""
import os,json,subprocess,types,time,statistics,asyncio
from pathlib import Path
from sqlalchemy import event,text
from starlette.requests import Request
import httpx
import supplier_effective_entry as S
from app.timbangan.detail.persistence import linked_pk as PK,linked_shipping as SH,linked_rust as LR
from app.timbangan import security
ROOT,OUT,C,Session=S.ROOT,S.OUT,S.C,S.Session
records=[];seen=set();originals={};baselines={};pending=[]
BASE110='2795897b81fbee1b134181aad0bcd6779ea2e5b7'
ORACLE_HASHES={'linked_shipping': '2bbfc82dae5a27e4c58016e47a6eae72fc7e8b28ce9735709592ae7f1753d481', 'linked_pk': '8614b903b2ee0cb6307446ac235b22d7fa1a69e1abaed596f0afd533952e6f32'}
def record(case,**kw):
 records.append(dict(case=case,**kw));(OUT/f'rust-reader-probe-{C}.json').write_text(json.dumps(records,indent=2))
def baseline(name):
 try:code=subprocess.check_output(['git','show',BASE110+':app/timbangan/detail/persistence/'+name+'.py'],text=True,stderr=subprocess.DEVNULL)
 except subprocess.CalledProcessError:code=(ROOT/'tools/oracle110'/(name+'.py')).read_text()
 import hashlib
 assert hashlib.sha256(code.encode()).hexdigest()==ORACLE_HASHES[name]
 m=types.ModuleType('exact110_'+name);m.__package__='app.timbangan.detail.persistence';exec(compile(code,'exact110_'+name+'.py','exec'),m.__dict__);return m
async def actor(ident=11):
 token=security.buat_token_bersama(ident,versi=1)
 r=Request(dict(type='http',path='/timbangan/api/v1/antrean/konteks',query_string=b'',headers=[(b'cookie',(security.NAMA_COOKIE+'='+token).encode())],scheme='http',server=('fixture',80)))
 return await security.butuh_akun(r)
async def bare(kind,ident,akun):
 r=await originals[kind](ident,akun);reader=r.pop('_reader','native-readonly');return r,reader
async def extra(kind,ident,akun):
 module=PK if kind=='pk'else SH;oracle=baselines[kind];oracle.settings=module.settings if kind=='pk'else getattr(oracle,'settings',None)
 # A successful runtime read must never call the Native reader or local business SQL.
 old_native=module.read_native;statements=[]
 async def never(*a,**kw):raise AssertionError('Unexpected Native shadow/fallback on valid Rust read')
 def sql(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
 module.read_native=never;event.listen(S.B.engine.sync_engine,'before_cursor_execute',sql)
 try:
  got,reader=await bare(kind,ident,akun);assert reader=='laravel-rust'
  business=[q for q in statements if any(x in q.lower()for x in('timbangan_transaksi','timbangan_muatan','timbangan_cetak','timbangan_jenis','timbangan_koreksi_siklus','timbangan_siklus_pengiriman','timbangan_penimbangan'))];assert not business,business
  assert all(any(x in q.lower()for x in('setelan_pabrik','hmu_companies','hmu_company_products','hmu_company_integrations'))for q in statements),statements
 finally:module.read_native=old_native;event.remove(S.B.engine.sync_engine,'before_cursor_execute',sql)
 record('successful-read-one-Rust-projection-zero-Native-business-SQL',kind=kind,Native_integration_policy_queries=len(statements))
 # Only fixture benchmarks compare both implementations; never production shadowing.
 timings={'native':[],'rust':[]}
 for _ in range(7):
  begin=time.perf_counter();expect=await oracle.read(ident,akun);timings['native'].append((time.perf_counter()-begin)*1000)
  begin=time.perf_counter();got,reader=await bare(kind,ident,akun);timings['rust'].append((time.perf_counter()-begin)*1000);assert reader=='laravel-rust'and got==expect
 med={k:statistics.median(v)for k,v in timings.items()};assert med['rust']<=max(med['native']*1.3,med['native']+10),med
 record('synthetic-warm-read-performance-no-significant-regression',kind=kind,median_ms=med,samples_ms=timings)
 # A prior image/binary lacking the capability must dispatch no new RPC.
 binary=os.environ['TERAFLOW_RUST_BIN'];old_stream=S.rr._KLIEN.stream;dispatch=[]
 await S.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/writer106');await S.rr.mulai()
 try:
  orig=S.rr._KLIEN.stream
  def spy(method,url,*a,**kw):dispatch.append(url);return orig(method,url,*a,**kw)
  S.rr._KLIEN.stream=spy
  result,reader=await bare(kind,ident,akun);assert reader=='native-readonly'and not dispatch and result==await oracle.read(ident,akun)
 finally:await S.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await S.rr.mulai()
 record('older-binary-no-capability-keeps-Native-before-new-dispatch',kind=kind)
 saved_stream=S.rr._KLIEN.stream
 def outage(*a,**kw):raise httpx.ReadTimeout('synthetic read outage before response')
 S.rr._KLIEN.stream=outage
 try:
  got,reader=await bare(kind,ident,akun);assert reader=='native-readonly'and got==await oracle.read(ident,akun)
 finally:S.rr._KLIEN.stream=saved_stream
 record('reader-outage-falls-back-to-exact-Native-read-no-write',kind=kind)
 for flag in('0','1'):
  os.environ['TERAFLOW_RUST_LINKED_DETAIL']=flag;got,reader=await bare(kind,ident,akun);assert reader==('native-readonly'if flag=='0'else'laravel-rust')and got==await oracle.read(ident,akun)
 record('independent-Rust-flag-preserves-UI-and-current-body',kind=kind)
 pending.append((kind,ident,akun))

async def role_tests(kind,ident,akun):
 oracle=baselines[kind]
 if kind=='pk':oracle.settings=PK.settings
 # Same signed Native product policy: role override, revocation and platform role.
 for grant,master,expected in [('admin','operator','ADMIN'),('operator','admin','PETUGAS'),('operator','superadmin','SUPERADMIN')]:
  async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET peran=:p WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'p':grant,'c':C});await db.execute(text('UPDATE users SET role=:r WHERE id=1'),{'r':master});await db.commit()
  a=await actor();assert a.role==expected
  got,reader=await bare(kind,ident,a);assert reader=='laravel-rust'and got==await oracle.read(ident,a)
  record('product-role-native-authority-parity',kind=kind,product=grant,master=master,effective=expected)
 async with Session()as db:await db.execute(text("UPDATE users SET role='operator'WHERE id=1"));await db.execute(text("UPDATE hmu_member_products SET peran='operator',aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
 assert await LR.read(kind,ident,akun)is None
 try:await actor();raise AssertionError('Revoked Native session accepted')
 except security.AksesDitolak:pass
 async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
 record('revoked-product-rejected-by-Rust-and-Native',kind=kind)

async def receipt_edges(ident,akun):
 from datetime import datetime,timezone
 from sqlalchemy import select
 from app.timbangan.models import TimbanganKoreksiSiklus as Receipt
 async with Session()as db:
  t=await db.get(S.T,ident);r=await db.scalar(select(Receipt).where(Receipt.transaksi_id==ident));original=(t.updated_at,r.kunci,dict(r.permintaan),r.status)
 try:
  for micro,version,status in[(0,None,'pending'),(1,0,'confirmed'),(123000,'0007-hash','pending'),(999999,'opaque-'+'a'*121,'confirmed')]:
   async with Session()as db:
    t=await db.get(S.T,ident);t.updated_at=datetime(2026,12,20,1,2,3,micro,tzinfo=timezone.utc);await db.flush();await db.refresh(t)
    r=await db.get(Receipt,original[1]);r.permintaan={**r.permintaan,'versi_tiket':S.B.service.versi_tiket(t),'versi_sumber':version};r.status=status;await db.commit()
   before=await S.all_state();got,reader=await bare('shipping',ident,akun);want=await baselines['shipping'].read(ident,akun);assert reader=='laravel-rust'and got==want and got['ticket']['shipping_cycle']['ack']==status and await S.all_state()==before
   assert got['ticket']['shipping_cycle']['source_version']==(None if version is None else str(version))
   record('receipt-exact-UTC-microseconds-current-version-opaque-source',microseconds=micro,source_version=version,status=status)
 finally:
  async with Session()as db:
   t=await db.get(S.T,ident);t.updated_at=original[0];r=await db.get(Receipt,original[1]);r.permintaan=original[2];r.status=original[3];await db.commit()
async def post_scope_race(kind,ident):
 module=PK if kind=='pk'else SH;checked=module.read
 async def race(*a,**kw):
  result=await checked(*a,**kw)
  async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET peran='admin'WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
  return result
 module.read=race
 try:
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=S.B.app),base_url='http://fixture',trust_env=False)as c:
   S.A.auth(c);z=await c.get('/timbangan/api/v1/'+('detail-transfer-pk'if kind=='pk'else'detail-pengiriman-siklus'),params={'id':ident});assert z.status_code==409 and z.json()['code']=='SESSION_CHANGED'and 'ticket'not in z.json()
 finally:
  module.read=checked
  async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET peran='operator'WHERE company_id=:c AND user_id=1 AND produk='teraflow'"),{'c':C});await db.commit()
 record('Native-delivery-gate-rejects-role-change-after-Rust-read',kind=kind)
async def finish():
 for kind,ident,akun in pending:
  await role_tests(kind,ident,akun)
  if kind=='shipping':
   await receipt_edges(ident,akun)
   await post_scope_race(kind,ident)
  old=LR._SOURCE_HASHES;LR._SOURCE_HASHES={**old,'app/timbangan/logic.py':'0'*64};LR.source_ok.cache_clear()
  try:
   result,reader=await bare(kind,ident,await actor());assert reader=='native-readonly'and result==await baselines[kind].read(ident,await actor())
  finally:LR._SOURCE_HASHES=old;LR.source_ok.cache_clear()
  record('unreviewed-source-pin-fails-closed-to-Native',kind=kind)
 from app.timbangan.main import health
 from starlette.responses import Response
 for flag in('0','1'):
  os.environ['TERAFLOW_RUST_LINKED_DETAIL']=flag;r=Response();await health(r);assert r.headers['x-teraflow-linked-readers']==('laravel-rust-ready'if flag=='1'else'native')
 record('paired-health-and-Rust-flag-report-effective-capability')
async def install():
 assert S.rr._KEMAMPUAN.get('detail_tertaut_v1')is True and LR.source_ok()
 for kind,module,name in [('pk',PK,'linked_pk'),('shipping',SH,'linked_shipping')]:
  originals[kind]=module.read;baselines[kind]=baseline(name)
  async def checked(ident,akun,kind=kind,module=module):
   oracle=baselines[kind]
   if kind=='pk':oracle.settings=module.settings
   expected=await oracle.read(ident,akun);got,reader=await bare(kind,ident,akun)
   assert got==expected,dict(kind=kind,ident=ident,expected=expected,actual=got)
   if LR.available(kind):assert reader=='laravel-rust',dict(kind=kind,id=ident,reader=reader)
   if got['state']=='detail'and kind not in seen:
    seen.add(kind);await extra(kind,ident,akun)
   record('exact110-full-response-parity',kind=kind,id=ident,state=got['state'],reader=reader)
   got['_reader']=reader;return got
  module.read=checked
 record('exact110-oracle-and-candidate-capability-loaded',capability=True)
