"""Queued byproduct identity delta on the existing first/draft/final writers."""
import os,sys,asyncio,json,uuid,hashlib
from pathlib import Path
import httpx
from sqlalchemy import text
from urllib.parse import urlsplit
_fixture_url=urlsplit(os.environ['DATABASE_URL'])
assert _fixture_url.hostname=='127.0.0.1' and _fixture_url.path.startswith('/uji_save_')
import external_plain_rust_entry as H
F,B,A,P,N,E=H.F,H.B,H.A,H.P,H.N,H.E
ROOT,OUT,C,KINDS=H.ROOT,H.OUT,H.C,H.KINDS
FLAG='TERAFLOW_RUST_QUEUED_EXTERNAL_IDENTITY'
BINARY=hashlib.sha256(Path(os.environ['TERAFLOW_RUST_BIN']).read_bytes()).hexdigest()
results=[]
def record(case,**kw):
 results.append(dict(case=case,**kw));(OUT/f'progress-{C}.json').write_text(json.dumps(dict(company=C,cases=results,binary_sha256=BINARY,production=False),indent=2))
async def post(c,k,p,**headers):return await F.post(c,k,p,**headers)
async def first(c,k,p,**headers):
 z=await post(c,k,p,**headers);assert z.status_code==200 and z.json().get('tersimpan')is True,(z.status_code,z.text[:500]);return z
async def new(c,k=KINDS[0],**opts):
 p=await F.payload(c,k,**opts);z=await first(c,k,p);return P.ident(z.json()),p,z
async def receipt(key):return await H.receipt(key)
async def masters():
 async with B.Session()as db:return{t:await db.scalar(text('SELECT count(*) FROM '+t))for t in ['timbangan_sopir','timbangan_kendaraan','timbangan_sopir_alias']}
async def rollback(path,p,answer,**opts):
 f=ROOT/'tools'/f'queue-identity-old99-{C}.json';f.write_text(json.dumps(dict(path=path,payload=p,answer=answer,queued=True,**opts)))
 try:
  child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_queue_identity_rollback.py'),env={**os.environ,'ROLLBACK_PAYLOAD':str(f),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release99-reader')},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);out,_=await child.communicate();assert child.returncode==0,out.decode()
 finally:f.unlink(missing_ok=True)
async def second(c,id,shape,action):
 p=await H.V.body(c,id,shape,action);z=await B.post(c,id,p);assert z.status_code==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust',z.text
 return p,z
async def api():
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  variants=[(k,shape,'both')for k in KINDS for shape in ['karung','curah']]+[(k,json.loads(await E.catalog(k))['bentuk'],'alias')for k in KINDS]+[(KINDS[0],'karung',mode)for mode in ['vehicle','driver','normalized']]
  for serial,(k,shape,mode)in enumerate(variants):
   catalog=await E.catalog(k);await E.set_catalog(k,json.dumps({**json.loads(catalog),'bentuk':shape}));outside=await H.protected()
   left_opts={'nomor_polisi':f'W {300+serial} NA'if mode in('both','vehicle')else'W 123 UJ','nama_sopir':f'Sopir Native100 {C} {serial}'if mode in('both','driver')else'Alias sintetis'if mode=='alias'else'sopir sintetis'if mode=='normalized'else'Sopir sintetis'}
   right_opts={'nomor_polisi':f'W {400+serial} RS'if mode in('both','vehicle')else'W 123 UJ','nama_sopir':f'Sopir Rust100 {C} {serial}'if mode in('both','driver')else'Alias sintetis'if mode=='alias'else'sopir sintetis'if mode=='normalized'else'Sopir sintetis'}
   p,q=await E.payload(c,k,shape,**left_opts),await E.payload(c,k,shape,**right_opts)
   os.environ[FLAG]='0';x=await first(c,k,p);left=P.ident(x.json());assert x.headers.get('x-teraflow-first-incoming-writer')is None
   os.environ[FLAG]='1';before=await masters();y=await first(c,k,q);right=P.ident(y.json());assert y.headers.get('x-teraflow-queued-external-identity-writer')=='laravel-rust'
   after=await masters();assert after['timbangan_sopir']==before['timbangan_sopir']+(mode in('both','driver'))and after['timbangan_kendaraan']==before['timbangan_kendaraan']+(mode in('both','vehicle'))and after['timbangan_sopir_alias']==before['timbangan_sopir_alias']
   async with B.Session()as db:
    t=await db.get(B.TimbanganTransaksi,right);assert t.nama_sopir==(right_opts['nama_sopir']if mode in('both','driver')else'Sopir sintetis')and t.nomor_polisi==right_opts['nomor_polisi']
   assert await H.normalized(left)==await H.normalized(right)
   saved=[(F.path(k),q,y.json())]
   await E.set_catalog(k,json.dumps({**json.loads(catalog),'bentuk':'curah'if shape=='karung'else'karung','nama':'Diubah setelah timbang','aktif':False}))
   for action in ['sementara','selesai']:
    await second(c,left,shape,action);body,z=await second(c,right,shape,action);saved.append((f'/timbangan/tiket/{right}',body,z.json()));assert await H.normalized(left)==await H.normalized(right)
   s=await B.snapshot(right);assert s['status_tiket']=='SELESAI'and s['audits'].count('SIMPAN_TIMBANG_1')==s['audits'].count('SIMPAN_SEMENTARA')==s['audits'].count('SIMPAN_TIMBANG_2')==1 and s['timbang1_kg']=='15000.0'
   before=await A.counts()
   for path,body,answer in saved:
    z=await c.post(path,data=body,headers=A.headers(body));assert z.status_code==200 and z.json()==answer and await A.counts()==before
    if serial==0:await rollback(path,body,answer);assert await A.counts()==before
   await E.set_catalog(k,json.dumps({**json.loads(catalog),'bentuk':shape}));assert await H.protected()==outside
   record('queued-external-native99-rust-whole-loop',kind=k,shape=shape,identity=mode,one_ticket=True,stage_audits=[1,1,1],same_frozen_rule=True,no_PF_effects=True)
   await E.set_catalog(k,catalog)
  # Identical requests deduplicate, while independent intents remain separate.
  opts={'nomor_polisi':'W 890 PA','nama_sopir':'Sopir paralel100 '+str(C)}
  p,q=await F.payload(c,KINDS[0],**opts),await F.payload(c,KINDS[0],**opts);before=await A.counts();m=await masters()
  zs=await asyncio.gather(*(first(c,KINDS[0],p)for _ in range(4)));id=P.ident(zs[0].json());after=await A.counts()
  assert len({P.ident(z.json())for z in zs})==1 and all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
  ma=await masters();assert ma['timbangan_sopir']==m['timbangan_sopir']+1 and ma['timbangan_kendaraan']==m['timbangan_kendaraan']+1
  other=P.ident((await first(c,KINDS[0],q)).json());assert other!=id;before=await A.counts();await first(c,KINDS[0],p);await first(c,KINDS[0],q);assert await A.counts()==before and await masters()==ma
  assert(await post(c,KINDS[0],{**p,'berat_kg':'14000'})).status_code==409
  record('queued-identity-parallel-and-distinct-intents',parallel=4,one_master_two_tickets=True,no_third_ticket=True)
  # Lost response after commit cannot call Native.
  p=await F.payload(c,KINDS[0],nomor_polisi='W 891 AK',nama_sopir='Sopir ACK100 '+str(C));original=B.rr._KLIEN.post;native=B.service._simpan_timbang_pertama_native
  async def forbidden(*a,**kw):raise AssertionError('Native forbidden after Rust dispatch')
  async def lost(*a,**kw):
   z=await original(*a,**kw);assert z.status_code==200,z.text;raise httpx.ReadTimeout('synthetic queued identity ACK lost after commit')
  B.rr._KLIEN.post=lost;B.service._simpan_timbang_pertama_native=forbidden
  try:z=await post(c,KINDS[0],p);assert z.status_code==503
  finally:B.rr._KLIEN.post=original;B.service._simpan_timbang_pertama_native=native
  before=await A.counts();m=await masters();z=await first(c,KINDS[0],p);assert await A.counts()==before and await masters()==m;await rollback(F.path(KINDS[0]),p,z.json())
  record('queued-identity-committed-ACK-no-fallback-exact99-replay')
  # Entire unit rolls back on audit failure, including both new identity masters.
  p=await F.payload(c,KINDS[0],nomor_polisi='W 892 RB',nama_sopir='Sopir rollback100 '+str(C));before=await A.counts();m=await masters();numbers=await P.numbers()
  async with B.Session()as db:
   await db.execute(text("CREATE FUNCTION fixture_queue_identity_fail()RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.aksi='SIMPAN_TIMBANG_1' THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$"));await db.execute(text('CREATE TRIGGER fixture_queue_identity_fail BEFORE INSERT ON timbangan_audit FOR EACH ROW EXECUTE FUNCTION fixture_queue_identity_fail()'));await db.commit()
  try:z=await post(c,KINDS[0],p);assert z.status_code==503 and await A.counts()==before and await masters()==m and await P.numbers()==numbers and await receipt(p['kunci'])is None
  finally:
   async with B.Session()as db:await db.execute(text('DROP TRIGGER fixture_queue_identity_fail ON timbangan_audit'));await db.execute(text('DROP FUNCTION fixture_queue_identity_fail()'));await db.commit()
  await first(c,KINDS[0],p);record('queued-identity-atomic-master-number-ticket-audit-receipt-rollback')
  # Native99 can create new intents and Rust reads them; format and capture timestamp are unchanged.
  p=await F.payload(c,KINDS[0],nomor_polisi='W 893 OL',nama_sopir='Sopir rollback99 '+str(C));await rollback(F.path(KINDS[0]),p,None,new_intent=True);answer=await receipt(p['kunci']);id=P.ident(answer);before=await A.counts()
  assert(await first(c,KINDS[0],p)).json()==answer and await A.counts()==before
  body,answer2=await second(c,id,'karung','sementara');await rollback(f'/timbangan/tiket/{id}',body,answer2.json());before=await A.counts()
  assert(await B.post(c,id,body)).json()==answer2.json()and await A.counts()==before
  record('exact99-native-new-first-and-draft-interoperate')
  from datetime import datetime,timezone,timedelta
  p=await F.payload(c,KINDS[0],nomor_polisi='W 894 TS',nama_sopir='Sopir cap100 '+str(C));cap=datetime.now(timezone.utc).isoformat();z=await first(c,KINDS[0],p,**{'x-timbangan-waktu':cap,'x-timbangan-luring':'1'});id=P.ident(z.json());before=await A.counts()
  assert(await first(c,KINDS[0],p,**{'x-timbangan-waktu':cap,'x-timbangan-luring':'1'})).json()==z.json()
  changed=(datetime.now(timezone.utc)+timedelta(seconds=1)).isoformat();assert(await post(c,KINDS[0],p,**{'x-timbangan-waktu':changed})).status_code==409 and await A.counts()==before
  async with B.Session()as db:t=await db.get(B.TimbanganTransaksi,id);assert t.dibuat_offline is True
  record('queued-capture-time-fingerprint-and-offline-mark-retained')
  # Cancel using the existing service route, then replay only the original receipts.
  for state in ['open','finished']:
   id,p,z=await new(c,nomor_polisi='W 895 VD',nama_sopir='Sopir void100 '+str(C));saved=[(F.path(KINDS[0]),p,z.json())]
   if state=='finished':
    for action in ['sementara','selesai']:
     body,z=await second(c,id,'karung',action);saved.append((f'/timbangan/tiket/{id}',body,z.json()))
    counts=await A.counts();denied=await c.post(f'/timbangan/transaksi/{id}/batal',data={'alasan':'Fixture batal operator selesai'});assert denied.status_code==303 and 'err='in denied.headers['location']and await A.counts()==counts
   async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as admin:
    admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1));cancel=await admin.post(f'/timbangan/transaksi/{id}/batal',data={'alasan':'Fixture batal sintetis'});assert cancel.status_code==303 and 'ok='in cancel.headers['location']
    counts=await A.counts();again=await admin.post(f'/timbangan/transaksi/{id}/batal',data={'alasan':'Fixture batal sintetis'});assert again.status_code==303 and await A.counts()==counts
   snapshot=await B.snapshot(id);assert snapshot['status_transaksi']=='VOID'and snapshot['audits'].count('VOID')==1
   for path,body,answer in saved:
    z=await c.post(path,data=body,headers=A.headers(body));assert z.status_code==200 and z.json()==answer and await B.snapshot(id)==snapshot and await A.counts()==counts
    if state=='open':await rollback(path,body,answer);assert await A.counts()==counts
   record('queued-identity-native-cancel-and-replay-no-resurrection',state=state,void_audits=1)

async def gates():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
        A.auth(c)
        if os.getenv('GATE_RESUME')!='tail':
            for i,gate in enumerate(['flag','first_external_queued_identity_v1','first_driver_identity_v1','first_new_vehicle_v1','old99']):
                p=await F.payload(c,KINDS[0],nomor_polisi=f'W {920+i} FB',nama_sopir=f'Sopir fallback100 {C} {i}')
                caps=dict(B.rr._KEMAMPUAN);binary=os.environ['TERAFLOW_RUST_BIN']
                if gate=='flag':os.environ[FLAG]='0'
                elif gate=='old99':
                    await B.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=str(ROOT/'tools/release99-reader');await B.rr.mulai()
                    assert not B.rr._KEMAMPUAN.get('first_external_queued_identity_v1')
                else:B.rr._KEMAMPUAN.pop(gate)
                original=B.rr._KLIEN.post;calls=[]
                async def forbid(*a,**kw):
                    calls.append(a[0]);raise AssertionError('Native selection must precede RPC')
                B.rr._KLIEN.post=forbid
                try:
                    z=await first(c,KINDS[0],p)
                    assert not calls and z.headers.get('x-teraflow-first-incoming-writer') is None
                    assert (await B.snapshot(P.ident(z.json())))['audits'].count('SIMPAN_TIMBANG_1')==1
                finally:
                    B.rr._KLIEN.post=original;os.environ[FLAG]='1'
                    if gate=='old99':
                        await B.rr.tutup();os.environ['TERAFLOW_RUST_BIN']=binary;await B.rr.mulai()
                    else:B.rr._KEMAMPUAN=caps
                before=await A.counts();assert (await first(c,KINDS[0],p)).json()==z.json() and await A.counts()==before
                record('queued-identity-native99-before-RPC',gate=gate)
            for i,flag in enumerate([FLAG,'TERAFLOW_RUST_FIRST_DRIVER_IDENTITY','TERAFLOW_RUST_FIRST_NEW_VEHICLE']):
                p=await F.payload(c,KINDS[0],nomor_polisi=f'W {930+i} BF',nama_sopir=f'Sopir backend100 {C} {i}')
                before=await A.counts();m=await masters();numbers=await P.numbers()
                await B.rr.tutup();os.environ[flag]='0';await B.rr.mulai();os.environ[flag]='1'
                try:
                    z=await post(c,KINDS[0],p)
                    assert z.status_code==409 and await A.counts()==before and await masters()==m and await P.numbers()==numbers and await receipt(p['kunci']) is None
                    if flag==FLAG:
                        stored=await F.payload(c,KINDS[0]);saved=await first(c,KINDS[0],stored)
                        assert saved.headers.get('x-teraflow-first-external-writer')=='laravel-rust'
                finally:
                    await B.rr.tutup();os.environ[flag]='1';await B.rr.mulai()
                record('backend-identity-flag-held-no-partial-write',flag=flag)
            changes=[
                ('alias',"UPDATE timbangan_sopir_alias SET sopir_id=911 WHERE kunci_nama='alias sintetis'","UPDATE timbangan_sopir_alias SET sopir_id=910 WHERE kunci_nama='alias sintetis'",409),
                ('supplier',"UPDATE suppliers SET status='nonaktif' WHERE id=1","UPDATE suppliers SET status='aktif' WHERE id=1",409),
                ('access',"UPDATE hmu_member_products SET aktif=false WHERE company_id=:c AND user_id=1 AND produk='teraflow'","UPDATE hmu_member_products SET aktif=true WHERE company_id=:c AND user_id=1 AND produk='teraflow'",403)]
            for i,(label,change,restore,status) in enumerate(changes):
                p=await F.payload(c,KINDS[0],nomor_polisi=f'W {940+i} ST',nama_sopir='Alias sintetis' if label=='alias' else f'Sopir stale100 {C} {i}')
                before=await A.counts();m=await masters();original=B.rr._KLIEN.post
                async def stale(*a,**kw):
                    async with B.Session() as db:
                        await db.execute(text(change),{'c':C});await db.commit()
                    return await original(*a,**kw)
                B.rr._KLIEN.post=stale
                try:
                    z=await post(c,KINDS[0],p)
                    assert z.status_code==status and await A.counts()==before and await masters()==m and await receipt(p['kunci']) is None
                finally:
                    B.rr._KLIEN.post=original
                    async with B.Session() as db:
                        await db.execute(text(restore),{'c':C});await db.commit()
                record('identity-snapshot-stale-after-plan',field=label,http=status)
            p=await F.payload(c,KINDS[0],nomor_polisi='W 945 PD',nama_sopir='Sopir pending100 '+str(C))
            original=B.rr._KLIEN.post;baseline={};m=await masters();numbers=await P.numbers()
            async def pending(*a,**kw):
                plan=json.loads(kw['json']['payload']);assert plan['queued_external_identity'] is True
                async with B.Session() as db:
                    db.add(B.TimbanganKiriman(kunci=plan['key'],akun_id=101,jalur=plan['path'],sidik=plan['fingerprint']));await db.commit()
                baseline.update(await A.counts());return await original(*a,**kw)
            B.rr._KLIEN.post=pending
            try:
                z=await post(c,KINDS[0],p)
                assert z.status_code==503 and await A.counts()==baseline and await masters()==m and await P.numbers()==numbers and await receipt(p['kunci']) is None
            finally:B.rr._KLIEN.post=original
            record('pending-after-preflight-not-owned-held',http=503)
            invalid=[('actor',{}, {'x-timbangan-akun':'102'},403),('key',{}, {'x-timbangan-kiriman':str(uuid.uuid4())},409),('capture',{}, {'x-timbangan-waktu':'invalid'},422),('weight',{'berat_kg':'-1'}, {},422),('karung',{'jumlah_karung':'1,5'}, {},422)]
            for i,(label,opts,headers,status) in enumerate(invalid):
                p=await F.payload(c,KINDS[0],nomor_polisi=f'W {950+i} VA',nama_sopir=f'Sopir invalid100 {C} {i}',**opts)
                before=await A.counts();m=await masters();numbers=await P.numbers();z=await post(c,KINDS[0],p,**headers)
                assert z.status_code==status and await A.counts()==before and await masters()==m and await P.numbers()==numbers and await receipt(p['kunci']) is None
                if label in ('weight','karung'):
                    p.update(berat_kg='15000',jumlah_karung='200')
                    assert (await first(c,KINDS[0],p)).headers.get('x-teraflow-queued-external-identity-writer')=='laravel-rust'
                record('queue-identity-header-domain-compatible',field=label,http=status)
        p=await F.payload(c,KINDS[0],nomor_polisi='W 960 AU',nama_sopir='Sopir auth100 '+str(C));before=await A.counts()
        token=B.security._token.buat_token(B.security._kunci(),akun_id=11,versi=1,umur_detik=60,ekstra={B.security.TANDA_BERSAMA:1,'company_id':83-C,'ruang_id':os.environ['HMU_RUANG_DATA']})
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as foreign:
            foreign.cookies.set(B.security.NAMA_COOKIE,token);z=await post(foreign,KINDS[0],p)
        assert z.status_code==401 and z.json()['tersimpan'] is False and await A.counts()==before and await receipt(p['kunci']) is None
        saved=await first(c,KINDS[0],p);before=await A.counts();id=P.ident(saved.json())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as admin:
            admin.cookies.set(B.security.NAMA_COOKIE,B.security.buat_token_bersama(12,versi=1))
            z=await post(admin,KINDS[0],p,**{'x-timbangan-akun':'102'})
            assert z.status_code==403 and await A.counts()==before
            body=await H.V.body(admin,id);z=await B.post(admin,id,body,**{'x-timbangan-akun':'102'})
            assert z.status_code==200
        async with B.Session() as db:
            t=await db.get(B.TimbanganTransaksi,id);assert t.dibuat_oleh_id==101 and t.timbang2_petugas_id==102
        record('foreign-tenant-key-owner-denied-fresh-second-actor-allowed')
        os.environ[FLAG]='0'
        try:
            id,_,z=await H.new(c,nomor_polisi='W 961 PL',nama_sopir='Sopir plain99 '+str(C))
            assert z.headers.get('x-teraflow-plain-external-incoming-writer')=='laravel-rust'
            p=await F.payload(c,'GABAH_KERING',nomor_polisi='W 962 IN',nama_sopir='Sopir internal '+str(C))
            assert (await first(c,'GABAH_KERING',p)).headers.get('x-teraflow-first-incoming-writer')=='laravel-rust'
        finally:os.environ[FLAG]='1'
        record('new-flag-does-not-disable-plain99-or-internal-queue')
        p=await F.payload(c,KINDS[0]);p['kunci']='';z=await c.post(F.path(KINDS[0]),data=p)
        assert z.status_code==303 and 'ok=' in z.headers.get('location','') and z.headers.get('x-teraflow-first-incoming-writer') is None
        p=await F.payload(c,KINDS[0]);p['kunci']='legacy-'+uuid.uuid4().hex;before=await A.counts();z=await post(c,KINDS[0],p)
        assert z.status_code==422 and await A.counts()==before
        record('no-uuid-native-invalid-queue-key-rejected')


async def prepare_ui(page,origin,k,mode,shape,identity,serial):
    from playwright.async_api import expect
    os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1' if mode=='react' else '0'
    os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1' if mode=='react' else '0'
    await page.goto(origin+'/timbangan/pilih/MASUK')
    await page.locator('a[href="'+F.path(k)+'"]').first.click()
    await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
    await expect(page.locator('#root')).to_have_count(1 if mode=='react' else 0)
    for det in await page.locator('form[data-simpan-luring] details').all():
        if not await det.get_attribute('open'):await det.locator('summary').first.click()
    if mode=='react':
        await page.locator('#inbound-supplier').fill('Pemasok sintetis')
        await page.get_by_role('option',name='Pemasok sintetis',exact=False).click()
    else:await page.locator('select[name=supplier_id]').select_option('1')
    plate=f'W {970+serial} UI' if identity in ('both','vehicle','alias-vehicle') else 'W 123 UJ'
    raw='Alias sintetis' if identity in ('alias','alias-vehicle') else f'Sopir UI100 {C} {serial}' if identity in ('both','driver') else 'Sopir sintetis'
    values=[('berat_kg','15000'),('nomor_polisi',plate),('nama_sopir',raw),('waktu',F.STAMP),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('berat_acuan_kg','9900'),('nomor_acuan','NOTA-SINTETIS')]
    for name,value in values:
        field=page.locator('[name="'+name+'"]')
        if await field.is_visible():await field.fill(value)
    key=await page.locator('[name=kunci]').input_value()
    return key,plate,'Sopir sintetis' if identity in ('alias','alias-vehicle','vehicle') else raw

async def finish_ui(page,origin,id,shape,expected_name):
    from playwright.async_api import expect
    await F.check_open(page,origin,id)
    await page.locator(f'a[href="/timbangan/tiket/{id}"]').click()
    for action in ['sementara','selesai']:
        await page.wait_for_function("document.querySelector('form[data-simpan-luring]')?._luringSiap===true")
        for det in await page.locator('form[data-simpan-luring] details').all():
            if not await det.get_attribute('open'):await det.locator('summary').first.click()
        for name,value in [('berat_kg','5000'),('jumlah_karung','200'),('tara_per_karung_kg','0,25'),('berat_acuan_kg','9900'),('nomor_acuan','NOTA-SINTETIS'),('waktu',F.STAMP)]:
            field=page.locator('[name="'+name+'"]')
            if await field.is_visible():await field.fill(value)
        key=await page.locator('[name=kunci]').input_value()
        async with page.expect_response(lambda z:z.request.method=='POST' and z.url==origin+f'/timbangan/tiket/{id}') as response:
            await page.locator('button[value="'+action+'"]').click()
        z=await response.value
        assert z.status==200 and z.headers.get('x-teraflow-second-writer')=='laravel-rust' and P.ident(await receipt(key))==id
        target='tiket' if action=='sementara' else 'transaksi'
        await page.wait_for_url('**/timbangan/'+target+'/'+str(id)+'?ok=*')
        await page.wait_for_load_state('networkidle')
    snapshot=await B.snapshot(id)
    assert snapshot['status_tiket']=='SELESAI' and snapshot['timbang1_kg']=='15000.0' and snapshot['timbang2_kg']=='5000.0'
    assert snapshot['audits'].count('SIMPAN_TIMBANG_1')==snapshot['audits'].count('SIMPAN_SEMENTARA')==snapshot['audits'].count('SIMPAN_TIMBANG_2')==1
    async with B.Session() as db:
        t=await db.get(B.TimbanganTransaksi,id);assert t.nama_sopir==expected_name
    await page.goto(origin+'/timbangan/transaksi')
    await expect(page.locator(f'[data-riwayat-id="{id}"]')).to_have_count(1)

async def browser():
    from playwright.async_api import async_playwright,expect
    async with A.fixture_server() as origin:
        async with async_playwright() as pw:
            engine=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
            try:
                cases=[(390,'react',KINDS[0],'karung','both'),(1280,'react',KINDS[1],'curah','alias'),(390,'native',KINDS[3],'karung','vehicle'),(1280,'native',KINDS[4],'curah','driver')]
                for serial,(width,mode,k,shape,identity) in enumerate(cases):
                    if serial<int(os.getenv('UI_SKIP','0')):continue
                    ctx=await engine.new_context(viewport={'width':width,'height':844},reduced_motion='reduce')
                    await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
                    await ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                    page=await ctx.new_page();page.on('dialog',lambda d:d.accept());errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
                    try:
                        key,plate,name=await prepare_ui(page,origin,k,mode,shape,identity,serial)
                        before=await A.counts();m=await masters()
                        await page.screenshot(path=str(OUT/f'{width}-{mode}-first.png'),full_page=True)
                        async with page.expect_response(lambda z:z.request.method=='POST' and z.url==origin+F.path(k)) as response:
                            await page.locator('form[data-simpan-luring] button[type=submit]').click()
                        z=await response.value;answer=await receipt(key);id=P.ident(answer)
                        assert z.status==200 and z.headers.get('x-teraflow-queued-external-identity-writer')=='laravel-rust'
                        after=await A.counts();assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
                        ma=await masters();assert ma['timbangan_sopir']==m['timbangan_sopir']+(identity in ('both','driver')) and ma['timbangan_kendaraan']==m['timbangan_kendaraan']+(identity in ('both','vehicle'))
                        await finish_ui(page,origin,id,shape,name)
                        await page.screenshot(path=str(OUT/f'{width}-{mode}-history.png'),full_page=True)
                        assert not errors,errors
                        record('operator-queued-identity-first-active-draft-finish-detail-history',width=width,mode=mode,kind=k,shape=shape,identity=identity,stage_audits=[1,1,1])
                    except Exception:
                        await page.screenshot(path=str(OUT/f'{width}-{mode}-failure.png'),full_page=True)
                        (OUT/f'{width}-{mode}-failure.html').write_text(await page.content());raise
                    finally:await ctx.close()
                # Existing Native cancel is exercised by the operator through its actual form.
                ctx=await engine.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
                await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
                await ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
                try:
                    key,_,_=await prepare_ui(page,origin,KINDS[0],'native','karung','both',8)
                    await page.locator('form[data-simpan-luring] button[type=submit]').click()
                    await page.wait_for_url('**/timbangan/transaksi/**');await page.wait_for_load_state('networkidle')
                    id=P.ident(await receipt(key));await page.goto(origin+f'/timbangan/tiket/{id}')
                    await page.wait_for_load_state('networkidle')
                    form=page.locator(f'form[action="/timbangan/transaksi/{id}/batal"]')
                    await page.locator('details.tk-actions > summary').click()
                    await form.locator('..').locator('summary').first.click()
                    await form.locator('[name=alasan]').fill('Fixture batal dari layar operator')
                    await form.get_by_role('button',name='Hapus tiket',exact=True).click()
                    await page.wait_for_url('**/timbangan/transaksi/'+str(id)+'?ok=*');await page.wait_for_load_state('networkidle')
                    snapshot=await B.snapshot(id);assert snapshot['status_transaksi']=='VOID' and snapshot['audits'].count('VOID')==1
                    await page.screenshot(path=str(OUT/'390-native-cancelled.png'),full_page=True)
                    record('operator-existing-native-cancel-keeps-one-history',width=390,void_audits=1)
                finally:await ctx.close()
            finally:await engine.close()

async def health_gate():
    from app.timbangan.main import health
    B.app.add_api_route('/timbangan/__fixture_health',health)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
        A.auth(c)
        z=await c.get('/timbangan/__fixture_health')
        assert z.status_code==200 and z.json()['skema']['selaras'] is True
        assert z.headers.get('x-teraflow-queued-external-identity-writer')=='laravel-rust-ready'
        caps=dict(B.rr._KEMAMPUAN)
        for item in ['flag','first_external_queued_identity_v1','first_driver_identity_v1','first_new_vehicle_v1']:
            if item=='flag':os.environ[FLAG]='0'
            else:B.rr._KEMAMPUAN.pop(item)
            try:
                z=await c.get('/timbangan/__fixture_health')
                assert z.status_code==200 and z.headers.get('x-teraflow-queued-external-identity-writer')=='native'
            finally:os.environ[FLAG]='1';B.rr._KEMAMPUAN=dict(caps)
        record('health-new-capability-and-identity-gates-reflect-runtime',modes=5)


async def recovery():
    import socket,uvicorn
    from playwright.async_api import async_playwright,expect
    # A real lost committed ACK uses the existing local queue and manual sync button.
    async with A.fixture_server() as origin:
        async with async_playwright() as pw:
            engine=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
            ctx=await engine.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
            await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
            await ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
            page=await ctx.new_page();page.on('dialog',lambda d:d.accept());original=B.rr._KLIEN.post
            try:
                key,plate,name=await prepare_ui(page,origin,KINDS[0],'react','karung','both',10)
                doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
                before=await A.counts();m=await masters()
                async def lost(*a,**kw):
                    z=await original(*a,**kw)
                    if a[0]==F.ENDPOINT:
                        assert z.status_code==200,z.text
                        raise httpx.ReadTimeout('synthetic queued UI ACK lost after commit')
                    return z
                B.rr._KLIEN.post=lost
                async with page.expect_response(lambda z:z.request.method=='POST' and z.url==origin+F.path(KINDS[0])) as response:
                    await page.locator('form[data-simpan-luring] button[type=submit]').click()
                z=await response.value
                assert z.status==503 and z.headers.get('x-teraflow-queued-external-identity-writer')=='laravel-rust'
                await expect(page.get_by_role('button',name='Coba sinkronkan',exact=True)).to_be_visible()
                after=await A.counts();ma=await masters()
                assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
                assert ma['timbangan_sopir']==m['timbangan_sopir']+1 and ma['timbangan_kendaraan']==m['timbangan_kendaraan']+1
                await page.screenshot(path=str(OUT/'390-react-ACK-pending.png'),full_page=True)
                B.rr._KLIEN.post=original
                async with page.expect_response(lambda z:z.request.method=='POST' and z.url==origin+F.path(KINDS[0])) as response:
                    await page.get_by_role('button',name='Coba sinkronkan',exact=True).click()
                assert (await response.value).status==200
                await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
                assert await page.evaluate('window.__fixtureDocument')==doc and await A.counts()==after and await masters()==ma
                assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key
                id=P.ident(await receipt(key))
                await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
                await finish_ui(page,origin,id,'karung',name)
                await page.screenshot(path=str(OUT/'390-react-ACK-history.png'),full_page=True)
                record('operator-queued-identity-ACK-sync-same-key-full-loop',width=390,same_document_before_open=True,stage_audits=[1,1,1])
            except Exception:
                await page.screenshot(path=str(OUT/'390-react-ACK-failure.png'),full_page=True)
                (OUT/'390-react-ACK-failure.html').write_text(await page.content());raise
            finally:B.rr._KLIEN.post=original;await ctx.close();await engine.close()
    # Exact99 old Native/React documents enqueue before server cutover and send afterwards.
    for serial,(width,mode,identity) in enumerate([(390,'native','both'),(1280,'react','alias-vehicle')]):
        os.environ['TERAFLOW_REACT_BARANG_MASUK_UI']='1' if mode=='react' else '0'
        os.environ['TERAFLOW_REACT_TIMBANG_KEDUA']='1' if mode=='react' else '0'
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(32);sock.setblocking(False)
        origin='http://127.0.0.1:'+str(sock.getsockname()[1])
        log=(OUT/f'old99-{mode}-{width}.log').open('w');old=None;server=None;task=None
        try:
            old=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/external_queue_identity_rollback.py'),env={**os.environ,'UJI_HTTP_FD':str(sock.fileno()),'TERAFLOW_RUST_BIN':str(ROOT/'tools/release99-reader')},pass_fds=(sock.fileno(),),stdout=log,stderr=asyncio.subprocess.STDOUT)
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as probe:
                for _ in range(200):
                    try:
                        z=await probe.get('/__fixture_build')
                        if z.status_code==200:
                            assert z.json()['commit']=='5d52a20b96741d9b9613ccca01b61332b5da0842';break
                    except httpx.HTTPError:pass
                    assert old.returncode is None;await asyncio.sleep(.05)
                else:raise AssertionError('Exact99 fixture did not start')
            async with async_playwright() as pw:
                engine=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
                ctx=await engine.new_context(viewport={'width':width,'height':844},reduced_motion='reduce')
                await ctx.add_cookies([dict(name=B.security.NAMA_COOKIE,value=B.security.buat_token_bersama(11,versi=1),url=origin)])
                await ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                page=await ctx.new_page();page.on('dialog',lambda d:d.accept())
                try:
                    key,plate,name=await prepare_ui(page,origin,KINDS[0],mode,'karung',identity,20+serial)
                    doc=await page.evaluate('window.__fixtureDocument=crypto.randomUUID()')
                    before=await A.counts();m=await masters()
                    await ctx.set_offline(True)
                    await page.locator('form[data-simpan-luring] button[type=submit]').click()
                    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status!=='terkirim'}")
                    assert await A.counts()==before and await masters()==m
                    assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key
                    old.terminate();await asyncio.wait_for(old.wait(),12);old=None
                    server=uvicorn.Server(uvicorn.Config(B.app,log_level='error',lifespan='off',timeout_graceful_shutdown=3))
                    task=asyncio.create_task(server.serve(sockets=[sock]))
                    while not server.started:await asyncio.sleep(.02)
                    async with page.expect_response(lambda z:z.request.method=='POST' and z.url==origin+F.path(KINDS[0])) as response:
                        await ctx.set_offline(False);await page.evaluate("window.dispatchEvent(new Event('online'))")
                    z=await response.value
                    assert z.status==200 and z.headers.get('x-teraflow-queued-external-identity-writer')=='laravel-rust'
                    await page.wait_for_function("async()=>{const q=await window.timbanganLuring.antrean();return q.length===1&&q[0].status==='terkirim'}")
                    assert await page.evaluate('window.__fixtureDocument')==doc
                    assert (await page.evaluate('window.timbanganLuring.antrean()'))[0]['kunci']==key
                    after=await A.counts();assert all(after[t]==before[t]+1 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
                    id=P.ident(await receipt(key))
                    await page.screenshot(path=str(OUT/f'old99-{mode}-{width}-sent.png'),full_page=True)
                    await page.get_by_role('link',name='Buka hasil',exact=True).first.click()
                    await finish_ui(page,origin,id,'karung',name)
                    await page.screenshot(path=str(OUT/f'old99-{mode}-{width}-history.png'),full_page=True)
                    record('exact99-old-queue-same-document-key-cutover-full-loop',width=width,mode=mode,identity=identity,one_ticket=True,stage_audits=[1,1,1])
                except Exception:
                    await page.screenshot(path=str(OUT/f'old99-{mode}-{width}-failure.png'),full_page=True)
                    (OUT/f'old99-{mode}-{width}-failure.html').write_text(await page.content());raise
                finally:await ctx.close();await engine.close()
        finally:
            if old and old.returncode is None:old.terminate();await asyncio.wait_for(old.wait(),12)
            if server:server.should_exit=True
            if task:await task
            log.close();sock.close()


async def race():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False) as c:
        A.auth(c)
        opts={'nomor_polisi':'W 896 RR','nama_sopir':'Sopir niat paralel100 '+str(C)}
        p,q=await F.payload(c,KINDS[0],**opts),await F.payload(c,KINDS[0],**opts)
        before=await A.counts();m=await masters();original=B.rr._KLIEN.post
        ready=asyncio.Event();plans=[]
        async def barrier(*a,**kw):
            if a[0]==F.ENDPOINT:
                plan=json.loads(kw['json']['payload'])
                assert plan['queued_external_identity'] is True and plan['driver_resolution']['mode']=='new' and plan['new_vehicle']['nomor_polisi']==opts['nomor_polisi']
                plans.append(plan['key'])
                if len(plans)==2:ready.set()
                await asyncio.wait_for(ready.wait(),1.5)
            return await original(*a,**kw)
        B.rr._KLIEN.post=barrier
        try:responses=await asyncio.gather(first(c,KINDS[0],p),first(c,KINDS[0],q))
        finally:B.rr._KLIEN.post=original
        assert len(set(plans))==2 and len({P.ident(z.json()) for z in responses})==2
        assert all(z.headers.get('x-teraflow-queued-external-identity-writer')=='laravel-rust' for z in responses)
        after=await A.counts();ma=await masters()
        assert all(after[t]==before[t]+2 for t in ['timbangan_transaksi','timbangan_audit','timbangan_kiriman'])
        assert ma['timbangan_sopir']==m['timbangan_sopir']+1 and ma['timbangan_kendaraan']==m['timbangan_kendaraan']+1 and ma['timbangan_sopir_alias']==m['timbangan_sopir_alias']
        retried=await asyncio.gather(first(c,KINDS[0],p),first(c,KINDS[0],q))
        assert [z.json() for z in retried]==[z.json() for z in responses] and await A.counts()==after and await masters()==ma
        record('two-prepared-queued-intents-concurrent-one-master-two-tickets',prepared_before_either_commit=True,receipts=2,first_audits=2)

async def main():
 try:
  await F.seed()
  from app.timbangan.models import TimbanganSopir
  async with B.Session()as db:
   db.add(TimbanganSopir(id=911,nama='Alias sintetis',kunci_nama='alias sintetis'));await db.flush();await db.execute(text("INSERT INTO timbangan_sopir_alias(kunci_nama,nama,sopir_id)VALUES('alias sintetis','Alias sintetis',910)"));await db.commit()
  await B.rr.mulai();assert B.rr._KEMAMPUAN.get('first_external_queued_identity_v1')
  phase=os.getenv('SAVE_PHASE','api')
  if phase=='api':await api()
  elif phase=='gates':await gates()
  elif phase=='health':await health_gate()
  elif phase=='race':await race()
  elif phase=='browser':await browser()
  elif phase=='recovery':await recovery()
  else:raise AssertionError(phase)
  (OUT/f'result-{C}.json').write_text(json.dumps(dict(outcome='PASS',company=C,cases=results,binary_sha256=BINARY,production=False),indent=2))
 finally:await B.rr.tutup();await B.engine.dispose()
if __name__=='__main__':asyncio.run(main())
