import asyncio,os,json
import common_master as C
from dataclasses import asdict
from jsonschema import Draft202012Validator
SPEC=json.loads((C.SOURCE/"contracts/openapi/riwayat-internal-v1.json").read_text())
CONTRACT=Draft202012Validator({"$ref":"#/components/schemas/MasterPenimbangan","components":SPEC["components"]})
original_decode=C.module._decode
def decode_checked(data):
 CONTRACT.validate(data)
 return original_decode(data)
C.module._decode=decode_checked
async def compare_data(account):
 async with C.Session() as db:
  result=await C.module.baca(db,account);assert result is not None,'Master must actually use Laravel'
  assert not db.in_transaction(),'Native DB must remain unopened across reader hop'
  for active in (False,True):
   actual=result.daftar(hanya_aktif=active);expected=await C.service.daftar_jenis(db,hanya_aktif=active)
   assert [C.attrs(r) for r in actual]==[C.attrs(r) for r in expected],('list',active)
  expected=await C.service.peta_aturan(db);assert result.peta==expected,'Every rule/precision must match'
  for direction in C.module.ARAH:
   assert [C.attrs(r) for r in result.daftar(arah=direction)]==[C.attrs(r) for r in await C.service.daftar_jenis(db,arah=direction)],direction
  assert [r.kode for r in result.jasa]==[r.kode for r in await C.service.daftar_jenis_jasa(db)]
  for code,rule in expected.items():assert result.tara[code]==(await C.service.tara_disarankan(db,supplier_id=None,aturan=rule))[0]
  return len(result.semua),len(result.aktif),len(result.peta)
async def main():
 C.protect();pairs=await C.clients();before=await C.snapshot();await C.reader.mulai();assert C.reader._PROSES
 report=[]
 try:
  for account,c in pairs:
   # Sesi/nonce asli diterbitkan server sebelum dua varian dibaca.
   await c.get('/timbangan/masuk')
   os.environ['TERAFLOW_RUST_MASTER']='1';sizes=await compare_data(account)
   for path in C.PATHS+['/timbangan/pilih/BEBAS','/timbangan/pilih/TRANSFER','/timbangan/pilih/RETUR_MASUK','/timbangan/pilih/RETUR_KELUAR','/timbangan/pilih/BOGUS','/timbangan/pilih/KELUAR','/timbangan/timbang/BOGUS']:
    responses=[]
    for flag in ('0','1'):
     os.environ['TERAFLOW_RUST_MASTER']=flag;r=await c.get(path);responses.append(r)
     if path in C.PATHS:assert r.status_code==200 and r.headers['x-teraflow-master-reader']==('native' if flag=='0' else 'laravel-rust'),(account.role,path,r.status_code,r.headers.get('x-teraflow-master-reader'))
    assert responses[0].status_code==responses[1].status_code and responses[0].headers.get('location')==responses[1].headers.get('location'),path
    if C.canonical(responses[0])!=C.canonical(responses[1]):
     C.ROOT.joinpath('evidence',C.tenant+'-native.html').write_text(responses[0].text)
     C.ROOT.joinpath('evidence',C.tenant+'-rust.html').write_text(responses[1].text)
     raise AssertionError((account.role,path,'HTML differs; inspect preserved full documents'))
    report.append(dict(role=account.role,path=path,status=responses[1].status_code,sizes=sizes))
  assert before==await C.snapshot(),'Read module changed business data/schema/accounts'
  C.receipt(C.tenant+'-master-parity.json',dict(cases=report,business_unchanged=True,native_session_closed_during_rpc=True))
  print(C.tenant,len(report),'master metadata/HTML parity PASS',flush=True)
 finally:await C.close(pairs)
asyncio.run(main())
