"""Private candidate delta; owned PostgreSQL only, unchanged PF188 stock writer."""
from supplier_effective_entry import *
import supplier_effective_entry as S
import return_incoming_entry as RI
from app.timbangan.retur_masuk import curah
from sqlalchemy import event
async def run():
 results=[]
 def rec(case,**kw):results.append(dict(case=case,**kw));(OUT/f'writer-progress-{C}.json').write_text(json.dumps(results,indent=2))
 os.environ[curah.FLAG]='1'
 from hmu_core import Warehouse,PenempatanGudang
 async with Session()as db:
  db.add(Warehouse(id=2,kode_fungsi='g2',nama_gudang='Gudang retur sintetis',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=C,lokasi_pabrik_id=1));await db.commit()
 async with httpx.AsyncClient(transport=httpx.ASGITransport(app=B.app),base_url='http://fixture',trust_env=False)as c:
  A.auth(c);ids=[]
  for customer in(1,1,2):
   p=await RI.payload(c,'stored','stored',supplier_id=str(customer),jumlah_karung='0',tara_lain_kg='0',tara_per_karung_kg='0',berat_acuan_kg='20');z=await RI.send(c,p);ids.append(P.ident(z.json()))
  tid=ids[0];file=ROOT/'tools'/f'bulk-writer-{C}.json';file.write_text(json.dumps(dict(ticket=tid,other=ids[1],wrong_customer=ids[2])))
  async def peer(op):
   p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bulk_audit_peer.py'),env={**os.environ,'BULK_AUDIT_FILE':str(file),'BULK_AUDIT_OPERATION':op},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
   data,_=await p.communicate();(OUT/('peer-'+op+'.log')).write_bytes(data);assert p.returncode==0,data.decode()[-2800:];return json.loads(file.read_text())
  async def form():
   z=await c.get(f'/timbangan/tiket/{tid}?mode=native');assert z.status_code==200,z.text[-500:]
   import re
   proof=re.search('name="retur_curah_proof" value="([a-f0-9]{64})"',z.text);assert proof,z.text[-2000:]
   p=await B.payload(c,tid,aksi='selesai',berat_kg='14980',jumlah_karung='0',tara_per_karung_kg='0',berat_acuan_kg='20',waktu=X.STAMP);p['retur_curah_proof']=proof.group(1);return p
  try:
   await peer('prepare');p=await form();before=await V.raw(tid)
   for change in({'retur_curah_proof':''},{'retur_curah_proof':'0'*64}):
    z=await B.post(c,tid,{**p,**change});assert z.status_code==422 and await V.raw(tid)==before,(z.status_code,z.text)
   rec('missing-stale-proof-holds-physical-and-audit')
   preview=await c.post(f'/timbangan/tiket/{tid}/pratinjau',data=p);assert preview.status_code==200 and preview.json()['tersedia']and await V.raw(tid)==before,preview.text;rec('preview20kg-readonly-proof-bound')
   # Snapshot all non-TF business tables to prove the candidate never writes PF.
   def peer_tables(d):return{k:v for k,v in d.items()if not(k.startswith('timbangan_')or k=='proses_terpadu')}
   protected=peer_tables(await all_state());trace=[]
   def trace_sql(conn,cursor,statement,parameters,context,executemany):
    if 'pg_advisory_xact_lock'in statement or 'FOR UPDATE'in statement.upper():trace.append(statement)
   event.listen(B.engine.sync_engine,'before_cursor_execute',trace_sql)
   try:zs=await asyncio.gather(*(B.post(c,tid,p)for _ in range(4)))
   finally:event.remove(B.engine.sync_engine,'before_cursor_execute',trace_sql)
   assert all(z.status_code==200 and z.json()==zs[0].json()for z in zs),[(z.status_code,z.text)for z in zs]
   final=await V.raw(tid);t=final['ticket'];assert t['status_tiket']=='SELESAI'and float(t['timbang1_kg'])==15000 and float(t['timbang2_kg'])==14980 and float(t['netto_timbangan_kg'])==20 and float(t['berat_barang_kg'])==20 and float(t['total_tara_kg'])==0 and t['jumlah_karung']==0
   assert len(final['audits'])==2 and peer_tables(await all_state())==protected
   locks='\n'.join(trace);(OUT/'lock-trace.txt').write_text(locks);a=next(i for i,x in enumerate(trace)if 'pg_advisory_xact_lock'in x);b=next(i for i,x in enumerate(trace)if 'outgoing_records'in x and 'FOR UPDATE'in x);d=next(i for i,x in enumerate(trace)if 'retur_rincian'in x and 'FOR UPDATE'in x);f=next(i for i,x in enumerate(trace)if 'FROM timbangan_transaksi'in x and 'FOR UPDATE'in x);assert a<b<d<f,trace
   rec('real-Native-final20-zero-bag-four-parallel-one-final-audit-no-PF-write',ticket=tid,locks='balance->origin->claim->ticket')
   # Flag off preserves current committed queue receipt, no fallback or second write.
   os.environ[curah.FLAG]='0';z=await B.post(c,tid,p);assert z.status_code==200 and z.json()==zs[0].json()and await V.raw(tid)==final;os.environ[curah.FLAG]='1';rec('flag-off-committed-receipt-replay-identical')
   # Finished Native replay validates same values and never reopens a zero-bag gate.
   z=await c.post(f'/timbangan/tiket/{tid}',data=p);assert z.status_code==303 and await V.raw(tid)==final,z.text;rec('plain-finished-Native-replay-no-extra-audit')
   rollback=ROOT/'tools'/f'bulk-rollback-{C}.json';rollback.write_text(json.dumps(dict(ticket=tid,payload=p,answer=zs[0].json())))
   try:
    child=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/'scripts/rust_save/bulk_writer_rollback.py'),env={**os.environ,'BULK_ROLLBACK':str(rollback)},stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT);data,_=await child.communicate();(OUT/'rollback107.log').write_bytes(data);assert child.returncode==0,data.decode()[-2500:]
   finally:rollback.unlink(missing_ok=True)
   assert await V.raw(tid)==final;rec('exact107-queue-and-plain-replay-zero-bag-same-ticket-audit')
   data=await peer('accept');assert data['accepted']['receipt_count']==1;before=await all_state();await peer('retry');assert await all_state()==before;rec('PF188-existing-accept20-one-receipt-retry-unmodified',**data['accepted'])
  finally:file.unlink(missing_ok=True)
 return results
