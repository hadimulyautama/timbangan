"""Stored cycle-shipping detail only. No writer, ACK, source refresh or stock call."""
import os
from decimal import Decimal
from sqlalchemy import select,text
from app.timbangan.db import sesi_db
from app.timbangan import service,logic,rincian_keluar,siklus_pengiriman as cycle
from app.timbangan.models import TimbanganCetak
from . import dao

def enabled():return os.getenv('TERAFLOW_REACT_DETAIL_SIKLUS','1')=='1'
def eligible(t,binding):
 return bool(binding and t.arah==logic.KELUAR and t.jenis_kode=='PENGIRIMAN' and t.cara_timbang=='DUA_KALI' and t.status_tiket=='SELESAI' and t.status_transaksi=='AKTIF' and not t.jasa and t.pengiriman_snapshot)
def scalar(v):
 if isinstance(v,Decimal):return str(v)
 if isinstance(v,dict):return {k:scalar(x)for k,x in v.items()}
 if isinstance(v,list):return [scalar(x)for x in v]
 return v
async def read_native(ident,akun):
 fallback={'state':'native','ticket':None}
 if not enabled():return fallback
 async with sesi_db()as db:
  if db.bind.dialect.name!='postgresql':return fallback
  await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
  await db.execute(text('SET TRANSACTION READ ONLY'))
  b=await service.ambil_transaksi(db,ident)
  if b is None:return {'state':'missing','ticket':None}
  t=b.trx;binding=await cycle.binding(db,ident)
  if not eligible(t,binding):return fallback
  if await service.pemeriksaan_transaksi(db,ident)is not None:return fallback
  prints=list(await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id==ident).order_by(TimbanganCetak.urutan)))
  view=await rincian_keluar.baca(db,t,None,prints,sumber_terikat=True)
  if not view['data']or not view['kelompok']:return fallback
  result=compose(t,b.pihak_tampil,prints,view,(await service.aturan_untuk(db,t.jenis_kode)).nama,binding,await cycle.state(db,t))
  if result['state']!='detail':return result
  ticket=result['ticket']
  # End the local read transaction before the existing bounded PF binding GET.
  await db.rollback()
 async with sesi_db()as db:
  await db.execute(text('SET TRANSACTION READ ONLY'))
  from types import SimpleNamespace
  label=await cycle.binding_status(db,akun,SimpleNamespace(id=ident))
 ticket['shipping_cycle']['binding_label']=label or'Binding belum dapat diperiksa.'
 return {'state':'detail','ticket':scalar(ticket)}

def compose(t,pihak,prints,view,rule_name,binding,receipt):
 fallback={'state':'native','ticket':None}
 if not view['data']or not view['kelompok']:return fallback
 ticket=dao.serialize(t,pihak,prints);ticket['jenis']=rule_name;ticket['pemeriksaan']=None
 # Preserve stored numbers verbatim; do not recompute or quantize physical weights.
 for key in dao.WEIGHTS:
  value=getattr(t,key)
  if value is not None and not Decimal(str(value)).is_finite():return fallback
  ticket[key]=None if value is None else str(value)
 state=receipt.status if receipt else 'missing'
 if state not in('missing','preparing','pending','confirmed'):return fallback
 groups=[]
 for g in view['kelompok']:
  groups.append(dict(customer_id=g['pelanggan_id'],customer=g['pelanggan'],subtotal=str(g['subtotal']),items=[dict(name=r.get('nama')or r['jenis_kode'],kind=r['jenis_kode'],unit=r.get('satuan')or'karung',quantity=str(r.get('jumlah',r['jumlah_karung'])),bags=r['jumlah_karung'],kg=str(r['berat_kg']),order=r.get('kode_perintah'))for r in g['baris']]))
 request=receipt.permintaan if receipt else{}
 version=request.get('versi_sumber')
 if version is not None and(type(version)not in(str,int)or len(str(version))>128):return fallback
 ticket['shipping_cycle']=dict(id=binding.siklus_id,ticket_id=t.id,ack=state,source_version=str(version)if version is not None else None,normative_kg=str(view['total_acuan']),groups=groups,binding_label='',physical_revision=str(t.jumlah_revisi),device=t.perangkat_kode or None)
 return {'state':'detail','ticket':scalar(ticket)}

async def read(ident,akun):
 from .linked_rust import read as rust_read
 result=await rust_read('shipping',ident,akun)
 if result is not None:return result
 return await read_native(ident,akun)
