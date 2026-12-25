"""Read-only supplier return workflow; PF authority and Native presentation remain."""
import os,hashlib
from pathlib import Path
from functools import lru_cache
from decimal import Decimal
from datetime import datetime,date
from types import SimpleNamespace as N
from urllib.parse import urlsplit
from sqlalchemy import select,text
from app.config import settings
from app.timbangan import service,logic,rincian_supplier as source
from app.timbangan.db import sesi_db
from app.timbangan.models import TimbanganCetak,TimbanganAkun
from . import dao,linked_rust as LR

_SOURCE_HASHES={'app/timbangan/rincian_supplier.py': '18522921db7c7619fbbb16a1dd22ef896edd4ad1580c9307deb9b17b307d43b8', 'app/timbangan/klien_produksi.py': 'b3e643bfb43af5677d41eb471fe814fe4cceda1bf4bac73b4c0fd17fc6db07ee'}
def enabled():return os.getenv('TERAFLOW_REACT_SUPPLIER_RETURN_DETAIL','1')=='1'
@lru_cache(maxsize=1)
def source_ok():
 root=Path(__file__).resolve().parents[4]
 try:return LR.source_ok()and bool(_SOURCE_HASHES)and all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in _SOURCE_HASHES.items())
 except OSError:return False
def eligible(t):
 return bool(t.arah=='RETUR_KELUAR'and t.jenis_kode=='RETUR_SUPPLIER'and t.cara_timbang=='DUA_KALI'and not t.jasa and t.status_tiket in('TERBUKA','SELESAI','DITUTUP_PAKSA')and t.status_transaksi in('AKTIF','VOID')and t.pengiriman_snapshot is None and t.lintasan_transfer is None and t.pengiriman_pk_id is None and type(t.supplier_id)is int and t.supplier_id>0)
def safe(value):
 if isinstance(value,dict):return {k:safe(v)for k,v in value.items()}
 if isinstance(value,list):return [safe(v)for v in value]
 if isinstance(value,Decimal):return str(value)
 if isinstance(value,(datetime,date)):return value.isoformat()
 return value
def compose(t,pihak,prints,people,name):
 ticket=dao.serialize(t,pihak,prints)
 ticket.update(jenis=name,pemeriksaan=None)
 for k in dao.WEIGHTS:
  v=getattr(t,k)
  if v is not None and not Decimal(str(v)).is_finite():raise ValueError('Stored result unavailable')
  ticket[k]=None if v is None else str(v)
 ticket['supplier_return']=dict(source=None,source_href=None,device=t.perangkat_kode or None,first_actor=people.get(t.timbang1_petugas_id),second_actor=people.get(t.timbang2_petugas_id),print_actors=[dict(sequence=p.urutan,name=people.get(p.oleh_id))for p in prints])
 return dict(state='detail',ticket=safe(ticket),_supplier_ref=dict(id=t.id,kode=t.kode,arah=t.arah,supplier_id=t.supplier_id))
def decode(body,ident,akun):
 raw,t,prints,binding,who=LR.unpack(body,ident,akun,supplier=True)
 if raw is None:return dict(state='missing',ticket=None),None
 ref=raw['supplier_ref']
 if type(ref)is not int or ref<=0:raise ValueError('Supplier identity unavailable')
 t.supplier_id=ref
 if raw['inspection']or binding or not eligible(t):return dict(state='native',ticket=None),None
 people=raw['people']
 if not isinstance(people,dict)or any(not k.isdecimal()or not isinstance(v,str)for k,v in people.items()):raise ValueError('Stored people unavailable')
 name=raw['rule_name']or(logic.JENIS_PETA[t.jenis_kode].nama if raw['rules_empty']else None)
 if not isinstance(name,str):raise ValueError('Commodity unavailable')
 return compose(t,service.BarisTransaksi(t,raw['supplier_name']).pihak_tampil,prints,{int(k):v for k,v in people.items()},name),None
async def native_local(ident):
 async with sesi_db()as db:
  if db.bind.dialect.name!='postgresql':return dict(state='native',ticket=None)
  await db.connection(execution_options={'isolation_level':'REPEATABLE READ'});await db.execute(text('SET TRANSACTION READ ONLY'))
  b=await service.ambil_transaksi(db,ident)
  if b is None:return dict(state='missing',ticket=None)
  t=b.trx
  if not eligible(t)or await service.pemeriksaan_transaksi(db,ident)is not None:return dict(state='native',ticket=None)
  prints=list(await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id==ident).order_by(TimbanganCetak.urutan)))
  ids={t.timbang1_petugas_id,t.timbang2_petugas_id}|{p.oleh_id for p in prints}
  people=dict((await db.execute(select(TimbanganAkun.id,TimbanganAkun.nama).where(TimbanganAkun.id.in_([i for i in ids if i])))).all())
  result=compose(t,b.pihak_tampil,prints,people,(await service.aturan_untuk(db,t.jenis_kode)).nama)
  await db.rollback()
  return result
def href(data):
 u=urlsplit(settings.produksi_web_url)
 if u.scheme not in('https','http')or not u.hostname or u.username or u.password or u.query or u.fragment:return None
 p=data.get('pengajuan')
 return settings.produksi_web_url.rstrip('/')+'/retur-supplier/'+str(p['id'])if isinstance(p,dict)and type(p.get('id'))is int and p['id']>0 else None
async def read(ident,akun,*,lihat=None):
 if not enabled()or not source_ok():return dict(state='native',ticket=None)
 result=await LR.read('supplier_return',ident,akun)
 if result is None:result=await native_local(ident)
 ref=result.pop('_supplier_ref',None)
 if result['state']=='detail':
  # Both local read transactions are closed before existing PF authorization/GET.
  data=await source.baca(N(**ref),akun,lihat=lihat)
  result['ticket']['supplier_return']['source']=safe(data)
  result['ticket']['supplier_return']['source_href']=href(data)
 return result
