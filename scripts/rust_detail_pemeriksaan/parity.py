import asyncio,os,json
import common_detail as C
from jsonschema import Draft202012Validator
spec=json.loads((C.SOURCE/'contracts/openapi/detail-v3.json').read_text())
validator=Draft202012Validator({'$ref':'#/components/schemas/Detail','components':spec['components']})
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 ids=json.loads((C.ROOT/'evidence'/f'{C.tenant}-pemeriksaan-seed.json').read_text())['ids'];report=[]
 try:
  for actor,c in pairs:
   for kind,ident in ids.items():
    legacy=await c.get('/timbangan/api/v2/detail',params={'id':ident})
    assert legacy.status_code==200 and legacy.json()['state']=='native' and legacy.json()['ticket'] is None
    replies=[]
    for flag in ('0','1'):
     os.environ['TERAFLOW_RUST_DETAIL']=flag
     r=await c.get(C.API,params={'id':ident,'kembali':'/timbangan/transaksi?q=fixture&batas=50&halaman=2&posisi='+str(ident)})
     assert r.status_code==200,(kind,r.status_code,r.text[:500]);j=r.json();validator.validate(j)
     assert r.headers['x-teraflow-detail-reader']==('native' if flag=='0' else 'laravel-rust'),(kind,r.headers)
     replies.append(j)
    assert replies[0]==replies[1],(actor.role,kind,'Native/Rust differ')
    assert j['state']==('native' if kind in ('open','unknown-status','duplicate','pending','masuk','shipping','integrated') else 'detail')
    assert 'PRIVATE-STEP-ONLY' not in r.text and 'langkah_ulang_timbang' not in r.text
    if j['ticket']:
     assert C.tenant in j['ticket']['pihak']
     assert j['ticket']['pemeriksaan']['status']=='SELESAI'
    report.append(dict(role=actor.role,kind=kind,id=ident,state=j['state']))
   for value in ('','0','-1','2147483648','x'):
    assert (await c.get(C.API,params={'id':value})).status_code==422
   assert (await c.get(C.API,params={'id':2147483647})).status_code==404
   assert (await c.get(C.API,params={'id':ids['closed']},headers={'X-TeraFlow-Scope':'different-scope'})).status_code==409
  assert before==await C.snapshot()
  C.receipt(C.tenant+'-pemeriksaan-parity.json',dict(cases=report,invalid_ids=15,missing=3,scope_rejected=3,business_unchanged=True))
  print(C.tenant,len(report),'detail Native/Rust pairs PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
