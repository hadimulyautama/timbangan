"""Customer return detail read; source and stock remain PadiFlow authorities."""
import os,hashlib
from pathlib import Path
from functools import lru_cache
from decimal import Decimal
from types import SimpleNamespace as N
from urllib.parse import urlsplit
from sqlalchemy import select,text
from app.config import settings
from app.timbangan import service,logic,rincian_retur as source,siklus_pengiriman as cycle
from app.timbangan.db import sesi_db
from app.timbangan.models import TimbanganCetak,TimbanganAkun
from . import dao,linked_rust as LR
from .supplier_return import safe
_SOURCE_HASHES={'app/timbangan/rincian_retur.py': '211d5d9518d96005289b9f46ae3597d6c318354a9515c9119c895a9ebfcf0bc4', 'app/timbangan/klien_produksi.py': '643e67c294e17b1a327e777d3724478ffb69cecbbe5a5157ff40a5117d4c4281', 'app/timbangan/detail/persistence/supplier_return.py': '58bdcfcbb2cd95cbc20bba157f7e4fac6b5ef9e7b47203ebcf93115894ac1039'}
def enabled():return os.getenv('TERAFLOW_REACT_CUSTOMER_RETURN_DETAIL','1')=='1'
@lru_cache(maxsize=1)
def source_ok():
 root=Path(__file__).resolve().parents[4]
 try:return LR.source_ok()and bool(_SOURCE_HASHES)and all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in _SOURCE_HASHES.items())
 except OSError:return False
def eligible(t):
 return bool(t.arah=='RETUR_MASUK'and t.jenis_kode=='RETUR_PELANGGAN'and t.cara_timbang=='DUA_KALI'and not t.jasa and t.status_tiket in('TERBUKA','SELESAI','DITUTUP_PAKSA')and t.status_transaksi in('AKTIF','VOID')and t.pengiriman_snapshot is None and t.lintasan_transfer is None and t.pengiriman_pk_id is None and type(t.pelanggan_id)is int and t.pelanggan_id>0)
def compose(t,pihak,prints,people,name):
 ticket=dao.serialize(t,pihak,prints);ticket.update(jenis=name,pemeriksaan=None)
 for k in dao.WEIGHTS:
  v=getattr(t,k)
  if v is not None and not Decimal(str(v)).is_finite():raise ValueError('Stored result unavailable')
  ticket[k]=None if v is None else str(v)
 ticket['customer_return']=dict(source=None,links={},device=t.perangkat_kode or None,first_actor=people.get(t.timbang1_petugas_id),second_actor=people.get(t.timbang2_petugas_id),print_actors=[dict(sequence=p.urutan,name=people.get(p.oleh_id))for p in prints])
 return dict(state='detail',ticket=safe(ticket),_customer_ref=dict(id=t.id,kode=t.kode,pelanggan_id=t.pelanggan_id,berat_acuan_kg=t.berat_acuan_kg,status_kontrol=t.status_kontrol))
def decode(body,ident,akun):
 raw,t,prints,binding,who=LR.unpack(body,ident,akun,customer=True)
 if raw is None:return dict(state='missing',ticket=None),None
 ref=raw['customer_ref']
 if type(ref)is not int or ref<=0:raise ValueError('Customer identity unavailable')
 t.pelanggan_id=ref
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
  if not eligible(t)or await cycle.binding(db,ident)or await service.pemeriksaan_transaksi(db,ident)is not None:return dict(state='native',ticket=None)
  prints=list(await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id==ident).order_by(TimbanganCetak.urutan)))
  ids={t.timbang1_petugas_id,t.timbang2_petugas_id}|{p.oleh_id for p in prints};people=dict((await db.execute(select(TimbanganAkun.id,TimbanganAkun.nama).where(TimbanganAkun.id.in_([i for i in ids if i])))).all())
  result=compose(t,b.pihak_tampil,prints,people,(await service.aturan_untuk(db,t.jenis_kode)).nama)
  await db.rollback();return result

def ident(v,nullable=True):
 if v is None and nullable:return None
 if type(v)is not int or not 0<v<=2147483647:raise ValueError('Source identity unavailable')
 return v
def text_value(v):
 if v is not None and not isinstance(v,str):raise ValueError('Source text unavailable')
 return v
def number(v,*,signed=False):
 if v is None or v=='None':return None
 if type(v)not in(str,int,float,Decimal):raise ValueError('Source quantity unavailable')
 n=Decimal(str(v))
 if not n.is_finite()or abs(n)>Decimal('99999999999999')or(not signed and n<0):raise ValueError('Source quantity unavailable')
 return str(v)
def project(view):
 data=view['data'];out=dict(status=view['status'],label=view['label'],pesan=view['pesan'],acuan=number(view['acuan']),data=None)
 if data is None:return out
 if not isinstance(data,dict):raise ValueError('Source unavailable')
 base=dict(tiket_id=ident(data.get('tiket_id'),False),kode_tiket=text_value(data.get('kode_tiket')),pelanggan_id=ident(data.get('pelanggan_id'),False),pengajuan_id=ident(data.get('pengajuan_id')),asal=None,penerimaan=None,muatan=[],total_rincian_kg=number(data.get('total_rincian_kg')),pemeriksaan=None,wajib_manual=data.get('wajib_manual',False))
 if type(base['wajib_manual'])is not bool:raise ValueError('Source manual status unavailable')
 origin=data.get('asal')
 if origin is not None:
  if not isinstance(origin,dict):raise ValueError('Source origin unavailable')
  base['asal']=dict(id=ident(origin.get('id'),False),kode=text_value(origin.get('kode')),pelanggan_id=ident(origin.get('pelanggan_id'),False),tiket_id=ident(origin.get('tiket_id')),tiket_kode=text_value(origin.get('tiket_kode')),kiriman_id=ident(origin.get('kiriman_id')))
  if base['asal']['pelanggan_id']!=base['pelanggan_id']:raise ValueError('Source customer differs')
 rows=data.get('muatan',[])
 if not isinstance(rows,list)or len(rows)>1000:raise ValueError('Source rows unavailable')
 for row in rows:
  if not isinstance(row,dict):raise ValueError('Source row unavailable')
  item={k:text_value(row.get(k))for k in('nama','merek','mutu','kemasan','satuan','pemilik','gudang','catatan')}
  if item['satuan']not in(None,'kg','karung'):raise ValueError('Source unit unavailable')
  item.update(outgoing_item_id=ident(row.get('outgoing_item_id')),**{k:number(row.get(k))for k in('ukuran_kg','berat_kg','tara_toleransi_kg')})
  bags=row.get('jumlah_karung')
  if bags is not None and(type(bags)is not int or bags<0):raise ValueError('Source bags unavailable')
  item['jumlah_karung']=bags;base['muatan'].append(item)
 check=data.get('pemeriksaan')
 if check is not None:
  if not isinstance(check,dict):raise ValueError('Source check unavailable')
  base['pemeriksaan']={**{k:text_value(check.get(k))for k in('status','alasan')},**{k:number(check.get(k),signed=k=='selisih_kg')for k in('berat_tiket_kg','berat_rincian_kg','selisih_kg','toleransi_kg')}}
 receipt=data.get('penerimaan')
 if receipt is not None:
  if not isinstance(receipt,dict):raise ValueError('Source receipt unavailable')
  base['penerimaan']=dict(id=ident(receipt.get('id'),False),kode=text_value(receipt.get('kode')),berat_stok_kg=number(receipt.get('berat_stok_kg')),waktu=text_value(receipt.get('waktu')))
 out['data']=base;return out
def links(view):
 u=urlsplit(settings.produksi_web_url)
 if u.scheme not in('https','http')or not u.hostname or u.username or u.password or u.query or u.fragment:return {}
 origin=settings.produksi_web_url.rstrip('/');d=view['data']
 if not d:return {}
 result={}
 if d['pengajuan_id']:result['proposal']=origin+'/retur/pengajuan/'+str(d['pengajuan_id'])
 if d['asal']:
  result['origin']=origin+'/barang-keluar/'+str(d['asal']['id'])
  if d['asal']['tiket_id']:result['origin_ticket']='/timbangan/transaksi/'+str(d['asal']['tiket_id'])
 if d['penerimaan']:result['receipt']=origin+'/retur/'+str(d['penerimaan']['id'])
 return result
async def read(ident,akun,*,lihat=None):
 if not enabled()or not source_ok():return dict(state='native',ticket=None)
 result=await LR.read('customer_return',ident,akun)
 if result is None:result=await native_local(ident)
 ref=result.pop('_customer_ref',None)
 if result['state']=='detail':
  # No local connection is held during the existing source authorization/GET.
  view=await source.status_sumber(N(**ref),akun,lihat=lihat)
  try:view=project(view)
  except(ValueError,TypeError,ArithmeticError):return dict(state='native',ticket=None)
  result['ticket']['customer_return']['source']=view
  result['ticket']['customer_return']['links']=links(view)
 return result
