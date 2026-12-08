import asyncio,os,json
import common_antrean as C
from jsonschema import Draft202012Validator,FormatChecker
spec=json.loads((C.SOURCE/'contracts/openapi/antrean-v1.json').read_text())
validator=Draft202012Validator({'$ref':'#/components/schemas/Page','components':spec['components']},format_checker=FormatChecker())
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 report=[]
 try:
  for actor,c in pairs:
   for size in (10,20,50,100):
    for page in (1,2,100):
     path=C.API+f'?batas={size}&halaman={page}';responses=[]
     for flag in ('0','1'):
      os.environ['TERAFLOW_RUST_ANTREAN']=flag;r=await c.get(path);assert r.status_code==200,(path,r.text[:200]);j=r.json();validator.validate(j)
      assert r.headers['x-teraflow-antrean-reader']==('native' if flag=='0' else 'laravel-rust'),(path,r.headers)
      responses.append(j)
     assert responses[0]==responses[1],(actor.role,path,'Native/Rust data differ')
     report.append(dict(role=actor.role,page=page,size=size,rows=len(j['baris']),total=j['total']))
   for q in ('PARTAI-'+C.tenant,'no-such-fixture','%','_','<b>'):
    r=await c.get(C.API,params={'q':q});assert r.status_code==200 and r.headers['x-teraflow-antrean-reader']=='native';validator.validate(r.json())
  # Shared pool adapter must preserve all three existing read modules.
  for actor,c in pairs:
   for path,header in [('/timbangan/acuan','x-teraflow-acuan-reader'),('/timbangan/pilih/MASUK','x-teraflow-master-reader'),('/timbangan/transaksi','x-teraflow-riwayat-reader')]:
    r=await c.get(path);assert r.status_code==200 and r.headers[header]=='laravel-rust',(path,r.headers)
  assert before==await C.snapshot()
  C.receipt(C.tenant+'-antrean-parity.json',dict(cases=report,search_native=15,existing_readers=9,business_unchanged=True,contract='OpenAPI3.1',snapshot='read-only repeatable-read per request'))
  print(C.tenant,len(report),'Partai API parity PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
