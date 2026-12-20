"""UI/read-only delta, owned canonical PG fixtures; no shipping writer changed."""
from supplier_effective_entry import *
from decimal import Decimal
import supplier_effective_entry as S
from app.timbangan import siklus_pengiriman as cycle
from app.timbangan.models import TimbanganSiklusPengiriman as Binding,TimbanganKoreksiSiklus as Receipt
from app.timbangan.detail.persistence import dao
async def run():
 results=[]
 def rec(name,**kw):results.append(dict(case=name,**kw));(OUT/f'linked-progress-{C}.json').write_text(json.dumps(results,indent=2))
 os.environ['TERAFLOW_REACT_DETAIL_SIKLUS']='1';os.environ['TERAFLOW_REACT_OPERATOR']='1';cases=[]
 async with Session()as db:
  for index,(ack,total)in enumerate([('pending',8000),('confirmed',10000),('missing',999),('confirmed',1000),('pending',8000)]):
   tid=await B.ticket();cases.append(dict(ticket=tid,cycle=str(uuid.uuid4()),ack=ack,total=total,pending_admin=index==4))
 for row in cases:
  async with Session()as db:
   t=await db.get(T,row['ticket']);t.arah='KELUAR';t.jenis_kode='PENGIRIMAN';t.timbang1_kg=5000;t.timbang2_kg=13040;t.berat_bermuatan_kg=13040;t.berat_kosong_kg=5000;t.netto_timbangan_kg=8040;t.total_tara_kg=40;t.tara_lain_kg=0;t.berat_barang_kg=8000;t.berat_acuan_kg=row['total'];t.selisih_kg=Decimal(8000)-row['total'];t.selisih_persen=(Decimal(8000)-row['total'])*100/row['total'];t.status_tiket='TERBUKA'if row['pending_admin']else'SELESAI';t.status_kontrol='SESUAI';t.timbang2_waktu=t.timbang1_waktu;t.timbang2_waktu_sistem=t.timbang1_waktu
   snapshot=dict(kiriman_id=910,kode_perintah='OUT-SYN',nomor_polisi='W 123 UJ',pelanggan='Kiriman bersama',sidik_sumber='a'*64,siklus_id=row['cycle'],versi_sumber=1,penerima=[dict(perintah_id=910+i,kode_perintah='OUT-SYN-'+str(i),pelanggan_id=i+1,pelanggan='Penerima sintetis '+str(i+1))for i in range(2)],muatan=[])
   for i,kg in enumerate([row['total']*3/4,row['total']/4]):snapshot['muatan'].append(dict(outgoing_item_id=910+i,perintah_id=910+i,kode_perintah='OUT-SYN-'+str(i),pelanggan_id=i+1,pelanggan='Penerima sintetis '+str(i+1),jenis_kode='BERAS',nama='Beras sintetis',berat_kg=str(kg),jumlah_karung=120 if i==0 else 40,tara_per_karung_kg='.25',satuan='karung',jumlah=120 if i==0 else 40))
   t.pengiriman_snapshot=snapshot;t.muatan[0].jenis_kode='PENGIRIMAN';t.muatan[0].jumlah_karung=160;t.muatan[0].tara_per_karung_kg=.25;t.muatan[0].berat_acuan_kg=row['total'];await db.flush()
   db.add(Binding(company_id=C,siklus_id=row['cycle'],transaksi_id=t.id,sidik_awal='a'*64,identitas_sumber={},akun_id=101));await db.flush();await db.refresh(t)
   db.add(Receipt(kunci=str(uuid.uuid4()),company_id=C,siklus_id=row['cycle'],transaksi_id=t.id,akun_id=101,sidik='b'*64,status='confirmed'if row['ack']=='missing'else row['ack'],permintaan=dict(versi_tiket='stale'if row['ack']=='missing'else B.service.versi_tiket(t),versi_sumber='opaque-1'),jawaban={}));await db.commit()
 file=ROOT/'tools'/f'linked-shipping-{C}.json';file.write_text(json.dumps(cases))
 try:
  p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/linked_shipping_peer.py'),env={**os.environ,'SHIPPING_FIXTURE':str(file)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);data,_=await p.communicate();(OUT/'peer-seed.log').write_bytes(data);assert p.returncode==0,data.decode()[-1800:]
  async with S.peer()as origin:
   old=KP.settings;KP.settings=replace(old,produksi_api_url=origin,produksi_api_token='synthetic-only',produksi_web_url=origin)
   try:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
     A.auth(c)
     if os.getenv('UJI_LINKED_PRINTS')=='1':
      from linked_prints_probe import seed
      await seed(cases)
     before=await all_state()
     for row in cases:
      tid=row['ticket'];z=await c.get('/timbangan/api/v1/detail-pengiriman-siklus',params={'id':tid});assert z.status_code==200,z.text
      d=z.json()
      if row['pending_admin']:
       assert d['state']=='native';normal=await c.get(f'/timbangan/transaksi/{tid}');assert normal.status_code==200 and 'name="teraflow-linked-shipping"'not in normal.text;html=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert html.status_code==200 and 'tertunda'in html.text;rec('open-pending-Admin-binding-keeps-whole-Native-path');continue
      assert d['state']=='detail'and d['ticket']['shipping_cycle']['ack']==row['ack'],d;assert Decimal(d['ticket']['shipping_cycle']['normative_kg'])==row['total']and Decimal(d['ticket']['berat_barang_kg'])==8000
      assert len(d['ticket']['shipping_cycle']['groups'])==2 and d['ticket']['shipping_cycle']['id']==row['cycle'];assert 'terkonfirmasi'in d['ticket']['shipping_cycle']['binding_label'],d
      assert z.headers['x-teraflow-detail-reader']==('laravel-rust'if os.getenv('UJI_LINKED_READERS')=='1'or os.getenv('UJI_LINKED_PRINTS')=='1'else'native-readonly')
      invariant=await all_state();parallel=await asyncio.gather(*(c.get('/timbangan/api/v1/detail-pengiriman-siklus',params={'id':tid})for _ in range(3)));assert all(x.status_code==200 and x.json()==d for x in parallel)and await all_state()==invariant;rec('parallel-retry-one-current-snapshot-no-writes',ack=row['ack'])
      assert z.headers['cache-control']=='private, no-store';rec('stored-normative-physical-cycle-current-receipt-same-Native-binding-GET',ack=row['ack'],normative=row['total'],physical=8000)
      html=await c.get(f'/timbangan/transaksi/{tid}?mode=native');assert html.status_code==200 and 'data-detail-keluar'in html.text
      z=await c.get('/timbangan/api/v1/detail-pengiriman-siklus',params={'id':tid},headers={'x-teraflow-scope':'wrong'});assert z.status_code==409
     assert await all_state()==before
     tid=cases[0]['ticket']
     for field,value in [('status_transaksi','VOID'),('status_tiket','DITUTUP_PAKSA'),('pengiriman_snapshot',{})]:
      async with Session()as db:
       t=await db.get(T,tid);oldvalue=getattr(t,field);setattr(t,field,value);await db.commit()
      try:
       invariant=await all_state();z=await c.get('/timbangan/api/v1/detail-pengiriman-siklus?id='+str(tid));assert z.status_code==200 and z.json()['state']=='native' and await all_state()==invariant;normal=await c.get(f'/timbangan/transaksi/{tid}');assert normal.status_code==200 and 'name="teraflow-linked-shipping"'not in normal.text
      finally:
       async with Session()as db:t=await db.get(T,tid);setattr(t,field,oldvalue);await db.commit()
      rec('unsupported-status-or-snapshot-keeps-whole-Native-path',field=field)
     from app.timbangan.models import TimbanganPemeriksaan
     async with Session()as db:p=TimbanganPemeriksaan(transaksi_id=tid);db.add(p);await db.flush();pid=p.id;await db.commit()
     try:
      invariant=await all_state();z=await c.get('/timbangan/api/v1/detail-pengiriman-siklus?id='+str(tid));assert z.json()['state']=='native' and await all_state()==invariant
     finally:
      async with Session()as db:await db.delete(await db.get(TimbanganPemeriksaan,pid));await db.commit()
     rec('inspection-keeps-whole-Native-path')
     async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=false WHERE company_id=:co AND user_id=1 AND produk='padiflow'"),{'co':C});await db.commit()
     try:
      invariant=await all_state();z=await c.get('/timbangan/api/v1/detail-pengiriman-siklus?id='+str(tid));assert z.status_code==200 and 'belum dapat diperiksa'in z.json()['ticket']['shipping_cycle']['binding_label'] and Decimal(z.json()['ticket']['berat_barang_kg'])==8000 and await all_state()==invariant,z.text
     finally:
      async with Session()as db:await db.execute(text("UPDATE hmu_member_products SET aktif=true WHERE company_id=:co AND user_id=1 AND produk='padiflow'"),{'co':C});await db.commit()
     rec('PF-permission-revocation-keeps-only-authorized-stored-ticket-binding-unavailable')
     async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as anon:
      invariant=await all_state();z=await anon.get('/timbangan/api/v1/detail-pengiriman-siklus?id='+str(tid));assert z.status_code in(303,401)and 'shipping_cycle'not in z.text and await all_state()==invariant
     rec('anonymous-session-no-ticket-disclosure')
     before=await all_state();rec('GET-native-and-React-DTO-all-business-tables-invariant',tables=len(before),old_frozen_reader_guard=dao.sumber_cocok())
     os.environ['TERAFLOW_REACT_DETAIL_SIKLUS']='0'
     try:z=await c.get('/timbangan/api/v1/detail-pengiriman-siklus?id='+str(cases[0]['ticket']));assert z.json()['state']=='native'
     finally:os.environ['TERAFLOW_REACT_DETAIL_SIKLUS']='1'
     from app.timbangan.main import health
     from starlette.responses import Response
     for flag in('0','1'):
      os.environ['TERAFLOW_REACT_DETAIL_SIKLUS']=flag;health_response=Response();await health(health_response);assert health_response.headers['x-teraflow-linked-shipping-detail']==('react-ready'if flag=='1'else'native')
     rec('flag-off-preserves-whole-Native-fallback-and-health-readiness')
     tid=cases[1]['ticket']
    if C==41 and os.getenv('UJI_LINKED_API_ONLY')!='1':
     from playwright.async_api import async_playwright,expect
     async with A.fixture_server()as tf:
      async with async_playwright()as pw:
       browser=await pw.chromium.launch(executable_path=str(ROOT/'tools/chrome/usr/lib/chromium/chromium-headless-shell'),args=['--no-sandbox','--disable-dev-shm-usage'])
       try:
        for width in(390,1280):
         ctx=await TR.context(browser,tf,width);page=await ctx.new_page();writes=[];errors=[];page.on('request',lambda q:writes.append(q.url)if q.method!='GET'else None);page.on('pageerror',lambda e:errors.append(str(e)))
         try:
          before=await all_state();await page.goto(tf+f'/timbangan/transaksi/{tid}');await expect(page.locator(f'[data-detail-shipping-cycle="{tid}"]')).to_be_visible();await expect(page.get_by_text('Konfirmasi acuan tersimpan diterima',exact=True)).to_be_visible();await page.get_by_role('button',name='Perbarui status baca',exact=True).click();await expect(page.get_by_role('button',name='Perbarui status baca',exact=True)).to_be_enabled();assert not writes and not errors and await all_state()==before,(writes,errors);button=page.get_by_role('button',name='Perbarui status baca',exact=True);await button.hover();style=await button.evaluate('(b)=>({color:getComputedStyle(b).color,background:getComputedStyle(b).backgroundColor})');assert style['color']!=style['background'],style;await page.mouse.move(0,0);await page.screenshot(path=str(OUT/f'linked-{width}.png'),full_page=True);assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');rec('React-normal-detail-HP-desktop-refresh-GET-only',width=width)
         finally:await ctx.close()
       finally:await browser.close()
   finally:KP.settings=old
 finally:file.unlink(missing_ok=True)
 return results
