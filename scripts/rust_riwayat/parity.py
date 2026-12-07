"""Whole Riwayat native HTTP parity; fixture DB only, no service query mock."""
import asyncio,os,json,hashlib
import common as C
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();results=[]
 await C.reader.mulai();assert C.reader._PROSES is not None and C.reader._PROSES.returncode is None,'Rust reader not ready'
 cases=['','&hal=2','&hal=9999','&cari=UJB-000007','&cari=UJB-000005','&cari=TIDAK-ADA','&cari=%25','&arah=RETUR','&arah=KELUAR','&status=NORMAL','&tiket=TERBUKA','&jenis=BEBAS','&dari=2026-01-01&sampai=2026-12-31']
 try:
  for account,client in pairs:
   for size in (10,20,50,100):
    for tail in cases:
     url='/timbangan/transaksi?per_halaman='+str(size)+tail
     os.environ['TERAFLOW_RUST_RIWAYAT']='0';a=await client.get(url);assert a.status_code==200,(url,a.status_code)
     os.environ['TERAFLOW_RUST_RIWAYAT']='1';n=len(C.queries);pn=len(C.page_queries);b=await client.get(url)
     if b.status_code!=200 or C.canonical(a)!=C.canonical(b):
      (C.ROOT/'evidence'/f'{C.tenant}-before.html').write_text(a.text);(C.ROOT/'evidence'/f'{C.tenant}-after.html').write_text(b.text);raise AssertionError((url,'HTML parity',b.status_code,b.headers.get('X-TeraFlow-Riwayat-Reader')))
     assert b.headers.get('X-TeraFlow-Riwayat-Reader')=='laravel-rust',(url,'not using Rust')
     # No Python history row/count/master query may remain on a successful handoff.
     statements=C.page_queries[pn:]
     (C.ROOT/'evidence/native-query-trace.json').write_text(json.dumps(statements,indent=2))
     assert not any('FROM timbangan_transaksi' in q or 'FROM timbangan_jenis' in q or 'FROM timbangan_pemeriksaan' in q for q in statements),(url,'Python still queried history')
     results.append(dict(role=account.role,size=size,query=tail,hash=C.canonical(b),native_page_sql=len(statements),native_total_sql=len(C.queries)-n,rust=True))
  assert before==await C.snapshot(),'Read endpoint changed fixture'
  report=dict(tenant=C.tenant,cases=len(results),binary_sha256=hashlib.sha256((C.BINARY).read_bytes()).hexdigest(),whole_data_handoff=True,business_fingerprint_unchanged=True,results=results)
  (C.ROOT/'evidence'/f'{C.tenant}-parity.json').write_text(json.dumps(report,indent=2));print(C.tenant,'whole Riwayat parity',len(results),'PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
