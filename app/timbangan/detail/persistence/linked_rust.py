"""One Rust local snapshot, canonical Native presentation, no shadow read."""
import os,json,time,base64,hashlib,hmac
from pathlib import Path
from functools import lru_cache
from decimal import Decimal
from datetime import datetime,date
from types import SimpleNamespace as N
import httpx
from app.config import settings
from app.timbangan import riwayat_rust as rr,service,pengiriman,lintasan_transfer,siklus_pengiriman as cycle,logic
from . import dao
PATH='/timbangan/api/v1/detail-tertaut'
_SOURCE_HASHES={'app/timbangan/detail/persistence/linked_shipping.py': '21f00990aba0feb60075e782a02554615318dc3c5127ff95feb0dfe91810c623', 'app/timbangan/detail/persistence/linked_pk.py': '85acb350487af54c3218a65eea11d890d367bfc06d097509ed76c50ad6c889c4', 'app/timbangan/detail/persistence/dao.py': '16bb72f3d5954754a4c80f3c42b5e5fdc1e931a00cd19bb351adf83e34313d38', 'app/timbangan/service.py': 'e16d09767dceceaf985c2a6c210310ed07352da1e9c28c2da71f150f47585470', 'app/timbangan/models.py': 'b3f3ff91ba103a79ca13f34a69c3ea395b33c75844743cd789a9f70fecccea76', 'app/timbangan/logic.py': '5295362897fa1de0a9c772ad3247e45e82d904c7dc3ae00e9510edd781a37aca', 'app/timbangan/pengiriman.py': '4f520f86c665c4e6d050677496977b674a96e82bcd9dcb4692a3d4180d0b3996', 'app/timbangan/rincian_keluar.py': 'a83422fe2872b897f166396f2a635dbb4f84d0c9a03d6cc6920ebc052f18d31a', 'app/timbangan/rincian_transfer.py': '366041c0c301d92f4af88ea8d2b80c7d16f8b4f3bddee5b6a4db6320c854b745', 'app/timbangan/lintasan_transfer.py': 'f654b035723d338fe2b9e691957a684515abbd6261097bc9e67fa093cd5d3532', 'app/timbangan/siklus_pengiriman.py': 'c59c1f7f67bfcf064f6229c901945f4ed6752cb960a6aefca9a61284dd409e16', 'app/timbangan/security.py': '2e4a6d72b5cec7128edfb09f2631197bef6fbef5e09a329fd0647c683eb75271', 'hmu_identitas/produk.py': 'f9002edea22aeb8ea8c56a44697c70a9ec220e08c97373d20209194c8d1f3476', 'hmu_identitas/peran.py': '73544af0e271e85ce87937e4cb184cad069be78b4a86ac335ce67b08605faa89'}

@lru_cache(maxsize=1)
def source_ok():
 root=Path(__file__).resolve().parents[4]
 try:return bool(_SOURCE_HASHES)and all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in _SOURCE_HASHES.items())
 except OSError:return False

def available(kind):
 from . import linked_shipping as shipping,linked_pk as pk,supplier_return as sr,customer_return as cr
 if kind=='shipping':ready=shipping.enabled();cap='detail_tertaut_v1'
 elif kind=='pk':ready=pk.enabled();cap='detail_tertaut_v1'
 elif kind=='supplier_return':ready=sr.enabled()and sr.source_ok()and os.getenv('TERAFLOW_RUST_SUPPLIER_RETURN_DETAIL','1')=='1';cap='detail_supplier_return_v1'
 elif kind=='customer_return':ready=cr.enabled()and cr.source_ok()and os.getenv('TERAFLOW_RUST_CUSTOMER_RETURN_DETAIL','1')=='1';cap='detail_customer_return_v1'
 else:return False
 return ready and os.getenv('TERAFLOW_RUST_LINKED_DETAIL','1')=='1'and settings.database_url.startswith(('postgresql','postgres:'))and source_ok()and rr._aktif()and rr._KLIEN is not None and rr._KUNCI is not None and rr._PROSES is not None and rr._PROSES.returncode is None and rr._KEMAMPUAN.get(cap)is True

def rows(values,columns):
 if not isinstance(values,list)or len(values)>4096:raise ValueError('Stored rows unavailable')
 result=[]
 for value in values:
  if not isinstance(value,dict)or set(value)!=set(columns):raise ValueError('Stored fields differ')
  value=dict(value)
  for k,v in value.items():
   if v is None:continue
   if k.endswith('_kg'):value[k]=float(v)
   elif k=='waktu':value[k]=datetime.fromisoformat(v)
  result.append(N(**value))
 return result

def unpack(body,ident,akun,*,supplier=False,customer=False):
 if not isinstance(body,dict)or set(body)!={'state','ticket'}:raise ValueError('Linked contract differs')
 if body['state']=='missing'and body['ticket']is None:return None,None,None,None,None
 if body['state']!='detail' or not isinstance(body['ticket'],dict):raise ValueError('Linked snapshot unavailable')
 raw=body['ticket']
 if set(raw)!=({'ticket','supplier_name','rule_name','rules_empty','inspection','binding','receipt','people','actor_info'}|({'supplier_ref'}if supplier else set())|({'customer_ref'}if customer else set())):raise ValueError('Linked snapshot fields differ')
 values=raw['ticket']
 extra=('pihak_nama','pengiriman_snapshot','lintasan_transfer','pengiriman_pk_id','pengiriman_pk_status','timbang1_petugas_id','timbang2_petugas_id','perangkat_kode','updated_at','muatan','penimbangan','cetak')
 if not isinstance(values,dict)or set(values)!=set(dao.SCALARS+dao.WEIGHTS+extra)or type(values['id'])is not int or values['id']!=ident:raise ValueError('Ticket identity differs')
 values=dict(values)
 for k in dao.WEIGHTS:
  if values[k]is not None:
   values[k]=float(values[k])
   if not Decimal(str(values[k])).is_finite():raise ValueError('Stored weight unavailable')
 for k in('timbang1_waktu','timbang2_waktu','timbang2_waktu_sistem','created_at','updated_at'):
  if values[k]is not None:values[k]=datetime.fromisoformat(values[k])
 values['tanggal']=date.fromisoformat(values['tanggal'])
 values['muatan']=rows(values['muatan'],dao.MUATAN);values['penimbangan']=rows(values['penimbangan'],dao.LANGKAH);prints=rows(values.pop('cetak'),dao.CETAK+('oleh_id',))
 t=N(**values);binding=raw['binding'];binding=N(**binding)if binding is not None else None
 who=raw['actor_info']
 if not isinstance(who,dict)or set(who)!={'akun_id','token_version','actor_id','actor_version'}or who['akun_id']!=akun.id or who['token_version']!=akun.token_version:raise ValueError('Actor changed')
 if binding and binding.company_id!=__import__('hmu_identitas.ruang_data',fromlist=['RuangData']).RuangData.lingkungan(wajib=True).company_id:raise ValueError('Binding scope differs')
 return raw,t,prints,binding,who

def decode(body,ident,kind,akun):
 fallback={'state':'native','ticket':None}
 raw,t,prints,binding,who=unpack(body,ident,akun)
 if raw is None:return {'state':'missing','ticket':None},None
 from . import linked_shipping as shipping,linked_pk as pk
 if raw['inspection']or not(shipping.eligible(t,binding)if kind=='shipping'else pk.eligible(t)):return fallback,None
 if kind=='pk'and pk.prepare(t)is None:return fallback,None
 name=raw['rule_name']
 if name is None and raw['rules_empty']:name=logic.JENIS_PETA[t.jenis_kode].nama
 if not isinstance(name,str):raise ValueError('Commodity unavailable')
 pihak=service.BarisTransaksi(t,raw['supplier_name']).pihak_tampil
 if kind=='pk':
  people=raw['people']
  if not isinstance(people,dict):raise ValueError('Stored people unavailable')
  people={int(k):v for k,v in people.items()}
  view=dict(lintasan=lintasan_transfer.teks(t.lintasan_transfer)or t.pihak_nama or'Belum tercatat',terstruktur=bool(t.lintasan_transfer),kemasan=(Decimal(str(t.total_tara_kg))-Decimal(str(t.tara_lain_kg or 0)))if t.status_tiket=='SELESAI'and t.total_tara_kg is not None else None,orang=people,karung=t.jumlah_karung if t.status_tiket=='SELESAI'else sum(m.jumlah_karung or 0 for m in t.muatan))
  return pk.compose(t,pihak,prints,view,name,akun),None
 groups=pengiriman.kelompok(t.pengiriman_snapshot)
 view=dict(data=t.pengiriman_snapshot,kelompok=groups,total_acuan=sum((g['subtotal']for g in groups),Decimal(0)))
 receipt=N(**raw['receipt'])if raw['receipt']is not None else None
 return shipping.compose(t,pihak,prints,view,name,binding,receipt),(binding.siklus_id,t.id,who)

async def read(kind,ident,akun):
 if not available(kind):return None
 from hmu_identitas.ruang_data import klaim_sesi
 claims=klaim_sesi()
 if not claims:return None
 params=dict(id=ident,kind=kind,actor=dict(id=akun.id,role=akun.role,token_version=akun.token_version))
 proof={**claims,'actor':akun.id,'role':akun.role,'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params}
 encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':'),allow_nan=False).encode()).decode().rstrip('=')
 signature=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
 try:
  async with rr._KLIEN.stream('GET','/api/v1/detail-tertaut',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':signature})as response:
   if response.status_code!=200:return None
   data=bytearray()
   async for chunk in response.aiter_bytes():
    data.extend(chunk)
    if len(data)>1024*1024:return None
  if kind=='customer_return':
   from .customer_return import decode as decode_return
   result,binding=decode_return(json.loads(data),ident,akun)
  elif kind=='supplier_return':
   from .supplier_return import decode as decode_return
   result,binding=decode_return(json.loads(data),ident,akun)
  else:result,binding=decode(json.loads(data),ident,kind,akun)
 except(httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError):return None
 # Rust transaction has ended before the existing GET; never ACK or a writer.
 if binding and result['state']=='detail':
  label=await cycle.binding_status_read(*binding)
  result['ticket']['shipping_cycle']['binding_label']=label or'Binding belum dapat diperiksa.'
 result['_reader']='laravel-rust'
 return result
