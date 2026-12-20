from bulk_extended_entry import *
async def run():
 results=[];os.environ.pop(curah.FLAG,None);assert curah.aktif(),'candidate default must be enabled after the targeted gates; flag0 rollback remains available'
 from hmu_core import Warehouse,PenempatanGudang
 async with Session()as db:
  db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang retur sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c)
  for index,(kind,physical)in enumerate([('finished_goods',0)]if os.getenv('BULK_V2_ROLLBACK')else[('finished_goods',0),('finished_goods',1),('fg_curah',0)]):
   p=await RI.payload(c,'stored','stored',jumlah_karung=str(physical),tara_lain_kg='0',tara_per_karung_kg='0',berat_acuan_kg='20');z=await RI.send(c,p);tid=P.ident(z.json());f=ROOT/'tools'/f'bulk-variant-{C}.json';f.write_text(json.dumps(dict(index=index,ticket=tid,kind=kind,physical=physical)))
   async def peer(op):
    child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bulk_variant_peer.py'),env={**os.environ,'BULK_VARIANT':str(f),'VARIANT_OPERATION':op},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);data,_=await child.communicate();(OUT/f'{kind}-{physical}-{op}.log').write_bytes(data);assert child.returncode==0,data.decode()[-2800:];return json.loads(f.read_text())
   try:
    await peer('prepare');html=await c.get(f'/timbangan/tiket/{tid}?mode=native');import re
    found=re.search('name="retur_curah_proof" value="([a-f0-9]{64})"',html.text);assert bool(found)==(physical==0)
    if index==0:
     async with Session()as db:await db.execute(text("UPDATE retur_rincian SET status_pemeriksaan='unknown' WHERE timbangan_transaksi_id=:id"),{'id':tid});await db.commit()
     blocked=await c.get(f'/timbangan/tiket/{tid}?mode=native');assert 'name="retur_curah_proof"'not in blocked.text
     denied=await B.payload(c,tid,aksi='selesai',berat_kg='14980',jumlah_karung='0',berat_acuan_kg='20',waktu=X.STAMP);denied['retur_curah_proof']=found.group(1);before=await V.raw(tid);z=await B.post(c,tid,denied);assert z.status_code==422 and await V.raw(tid)==before
     async with Session()as db:await db.execute(text("UPDATE retur_rincian SET status_pemeriksaan='menunggu_timbang'WHERE timbangan_transaksi_id=:id"),{'id':tid});await db.commit()
     results.append(dict(case='unknown-authoritative-status-no-proof-no-write'))
     for column,value in [('supplier_id',1),('terkunci',True)]:
      async with Session()as db:await db.execute(text('UPDATE timbangan_transaksi SET '+column+'=:v WHERE id=:id'),{'v':value,'id':tid});await db.commit()
      blocked=await c.get(f'/timbangan/tiket/{tid}?mode=native');assert 'name="retur_curah_proof"'not in blocked.text
      async with Session()as db:await db.execute(text('UPDATE timbangan_transaksi SET '+column+'=:v WHERE id=:id'),{'v':None if column=='supplier_id'else False,'id':tid});await db.commit()
     results.append(dict(case='extra-supplier-or-locked-ticket-not-eligible-default-on'))
    p=await B.payload(c,tid,aksi='selesai',berat_kg='14980',jumlah_karung=str(physical),tara_per_karung_kg='0',berat_acuan_kg='20',waktu=X.STAMP)
    if found:p['retur_curah_proof']=found.group(1)
    z=await B.post(c,tid,p);assert z.status_code==200,z.text;raw=await V.raw(tid);assert float(raw['ticket']['berat_barang_kg'])==20 and raw['ticket']['status_tiket']=='SELESAI'and len(raw['audits'])==2
    data=await peer('receive');before=await all_state()
    if os.getenv('BULK_V2_ROLLBACK'):
     replay=ROOT/'tools'/f'bulk-v2-rollback-{C}.json';replay.write_text(json.dumps(dict(ticket=tid,payload=p,answer=z.json())))
     try:
      async with S.peer()as origin:
       child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bulk_writer_rollback.py'),env={**os.environ,'BULK_ROLLBACK':str(replay),'BULK_PF_ORIGIN':origin},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);out,_=await child.communicate();(OUT/'rollback-v2.log').write_bytes(out);assert child.returncode==0,out.decode()[-3000:]
     finally:replay.unlink(missing_ok=True)
     assert await all_state()==before;results.append(dict(case='exact107-v2-reader-replay-after-PF-receipt-stock-audit-all-tables-invariant'))
    again=await B.post(c,tid,p);assert again.status_code==200 and again.json()==z.json()and await all_state()==before and await V.raw(tid)==raw
    results.append(dict(case='real-candidate-finalization-to-PF188-v2-receipt-default-on',kind=kind,physical=physical,**data['proof']));(OUT/f'variants-progress-{C}.json').write_text(json.dumps(results,indent=2))
   finally:f.unlink(missing_ok=True)
 return results
