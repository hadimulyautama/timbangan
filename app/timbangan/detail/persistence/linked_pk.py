"""Read stored vehicle-linked PK detail only. No peer request or synchronization."""
import os
from decimal import Decimal
from urllib.parse import urlsplit
from sqlalchemy import select,text
from app.config import settings
from app.timbangan import service,rincian_transfer
from app.timbangan.db import sesi_db
from app.timbangan.models import TimbanganCetak
from . import dao

def enabled():return os.getenv('TERAFLOW_REACT_DETAIL_PK','1')=='1'

def eligible(t):
 return bool(t.arah=='TRANSFER' and t.jenis_kode=='TRANSFER' and t.cara_timbang=='DUA_KALI' and not t.jasa and type(t.pengiriman_pk_id)is int and 0<t.pengiriman_pk_id<=2147483647 and t.pengiriman_snapshot is None and t.status_tiket in('TERBUKA','SELESAI','DITUTUP_PAKSA') and t.status_transaksi in('AKTIF','VOID'))

def number(value):
 if value is None:return None
 n=Decimal(str(value))
 if not n.is_finite() or n<0:raise ValueError('Stored PK quantity unavailable')
 return str(value)

async def read_native(ident,akun):
 fallback={'state':'native','ticket':None}
 if not enabled():return fallback
 async with sesi_db()as db:
  if db.bind.dialect.name!='postgresql':return fallback
  await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
  await db.execute(text('SET TRANSACTION READ ONLY'))
  b=await service.ambil_transaksi(db,ident)
  if b is None:return {'state':'missing','ticket':None}
  t=b.trx
  if not eligible(t) or await service.pemeriksaan_transaksi(db,ident)is not None:return fallback
  if prepare(t)is None:return fallback
  prints=list(await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id==ident).order_by(TimbanganCetak.urutan)))
  view=await rincian_transfer.baca(db,t,None,prints)
  result=compose(t,b.pihak_tampil,prints,view,(await service.aturan_untuk(db,t.jenis_kode)).nama,akun)
  await db.rollback()
  return result

def prepare(t):
 route=t.lintasan_transfer
 if not isinstance(route,dict) or route.get('versi')!=1 or any(not isinstance(route.get(k),dict) or not isinstance(route[k].get('nama'),str)for k in('asal','tujuan')):return None
 plan=route.get('_pengiriman_pk')
 if not isinstance(plan,dict) or type(plan.get('id'))is not int or plan['id']!=t.pengiriman_pk_id:return None
 status=t.pengiriman_pk_status
 if status not in(None,'baru','tertunda','menunggu_admin','selesai'):return None
 items=plan.get('items') or []
 if not isinstance(items,list) or len(items)>200:return None
 rows=[]
 for item in items:
  if not isinstance(item,dict) or not isinstance(item.get('lot'),str) or len(item['lot'])>200:return None
  rows.append(dict(lot=item['lot'],kg=number(item.get('berat_kg'))))
 return status,rows,plan

def compose(t,pihak,prints,view,rule_name,akun):
 fallback={'state':'native','ticket':None}
 data=prepare(t)
 if data is None:return fallback
 status,rows,plan=data
 ticket=dao.serialize(t,pihak,prints)
 for key in dao.WEIGHTS:
  v=getattr(t,key)
  if v is not None and not Decimal(str(v)).is_finite():return fallback
  ticket[key]=None if v is None else str(v)
 ticket['jenis']=rule_name;ticket['pemeriksaan']=None
 origin=urlsplit(settings.produksi_web_url)
 href=settings.produksi_web_url.rstrip('/')+'/transfer-bertahap?pengiriman='+str(t.pengiriman_pk_id) if origin.scheme in('https','http') and origin.hostname and not origin.username and not origin.password and not origin.query and not origin.fragment else None
 ticket['transfer']=dict(lintasan=view['lintasan'],terstruktur=view['terstruktur'],kemasan=None if view['kemasan']is None else str(view['kemasan']),karung=view['karung'],perangkat_kode=t.perangkat_kode,petugas1=view['orang'].get(t.timbang1_petugas_id),petugas2=view['orang'].get(t.timbang2_petugas_id),petugas_cetak=[dict(urutan=p.urutan,nama=view['orang'].get(p.oleh_id))for p in prints],padi_href=None,audit_href='/timbangan/audit'if akun.is_super else None)
 ticket['linked_pk']=dict(journey_id=t.pengiriman_pk_id,ticket_id=t.id,sync_status=status,source_kg=number(plan.get('total')),items=rows,padi_href=href)
 return {'state':'detail','ticket':ticket}

async def read(ident,akun):
 from .linked_rust import read as rust_read
 result=await rust_read('pk',ident,akun)
 if result is None:result=await read_native(ident,akun)
 if result['state']=='detail'and result['ticket']['linked_pk']['sync_status']!='selesai':
  # Kontrak layar ini hanya mengenal "menunggu otomatis". Saat integrasi mati
  # tidak ada yang akan menyelesaikannya; halaman server yang menjelaskannya.
  from app.timbangan import mode_mandiri
  async with sesi_db()as db:
   if await mode_mandiri.aktif(db):return {'state':'native','ticket':None}
 return result
