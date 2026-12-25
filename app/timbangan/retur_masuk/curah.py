"""Gated Native exception for explicitly linked zero-container returns.

PF188 owns origin, claims and stock. This module only reads its established
shared-DB contract; it never receives stock or calls the Admin-only HTTP DTO.
"""
import hashlib,json,os
from decimal import Decimal,InvalidOperation
from sqlalchemy import text
from hmu_identitas.ruang_data import RuangData
FLAG='TERAFLOW_NATIVE_RETUR_MASUK_CURAH'
PF_BALANCE_LOCK=184732901  # PF188 barang_keluar._kunci_saldo_keluar; do not change independently.
def aktif():return os.getenv(FLAG,'1')=='1'
def number(value):
 if isinstance(value,bool):raise ValueError('Angka sumber tidak sah.')
 n=Decimal(str(value))
 if not n.is_finite()or n<0 or n>Decimal('1000000'):raise ValueError('Angka sumber tidak sah.')
 return n
def ident(value):
 if type(value)is not int or value<=0:raise ValueError('Identitas sumber tidak sah.')
 return value
async def descriptor(db,kode,akun,*,lock=False):
 if not aktif()or db.bind.dialect.name!='postgresql':return None
 t=(await db.execute(text("""SELECT id,kode,arah,jenis_kode,cara_timbang,status_tiket,status_transaksi,
 pelanggan_id,supplier_id,purchase_batch_id,pk_purchase_batch_id,terkunci,jasa,jasa_id,pengiriman_pk_id,pengiriman_snapshot,lintasan_transfer,timbang1_kg,jumlah_revisi
 FROM timbangan_transaksi WHERE kode=:code"""),{'code':kode})).mappings().first()
 if not t or t['arah']!='RETUR_MASUK'or t['jenis_kode']!='RETUR_PELANGGAN'or t['cara_timbang']!='DUA_KALI'or t['status_tiket']!='TERBUKA'or t['status_transaksi']!='AKTIF'or t['jasa']or t['terkunci']or any(t[k]is not None for k in('supplier_id','purchase_batch_id','pk_purchase_batch_id','jasa_id','pengiriman_pk_id','pengiriman_snapshot','lintasan_transfer')):return None
 room=RuangData.lingkungan(wajib=True)
 room.cocokkan(await db.scalar(text("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'")))
 if getattr(akun,'role',None)not in('PETUGAS','ADMIN','SUPERADMIN')or not akun.akun_id or not akun.user_id:return None
 allowed=await db.scalar(text("""SELECT EXISTS(SELECT 1 FROM produksi_akun a JOIN users u ON u.id=a.user_id
 JOIN hmu_company_memberships m ON m.user_id=u.id AND m.company_id=:company AND m.aktif
 JOIN hmu_member_products p ON p.user_id=u.id AND p.company_id=m.company_id AND p.produk='teraflow' AND p.aktif
 JOIN hmu_company_products c ON c.company_id=m.company_id AND c.produk='teraflow' AND c.aktif
 WHERE a.id=:account AND u.id=:user AND a.status='aktif' AND u.status='aktif')"""),dict(company=room.company_id,account=akun.akun_id,user=akun.user_id))
 if not allowed:return None
 from app.timbangan.klaim.persistence import dao as klaim_dao
 if await klaim_dao.lengkap(db):
  # PadiFlow menilai asal, jumlah, dan sisa returnya, lalu menyatakannya di
  # klaim. `sidik` muatannya ikut dibuktikan supaya perubahan tetap terlihat.
  if lock:await db.execute(text('SELECT id FROM timbangan_transaksi WHERE id=:id FOR UPDATE'),{'id':t['id']})
  k=await klaim_dao.klaim_hidup(db,t['id']);isi=k.rincian or{}if k else{}
  if not k or k.pemakai!='retur_pelanggan'or k.status!='dipegang'or isi.get('curah')is not True or not isi.get('pelanggan_id')or isi['pelanggan_id']!=t['pelanggan_id']:return None
  state=dict(contract=2,room=room.klaim(),actor=akun.akun_id,ticket=dict(t),claim=dict(kunci=k.kunci,rincian=isi))
  return hashlib.sha256(json.dumps(state,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
 tables=await db.scalar(text("SELECT to_regclass('retur_rincian') IS NOT NULL AND to_regclass('outgoing_items') IS NOT NULL AND to_regclass('customer_returns') IS NOT NULL"))
 if not tables:return None
 r=(await db.execute(text('SELECT id,outgoing_record_id FROM retur_rincian WHERE timbangan_transaksi_id=:id'),{'id':t['id']})).mappings().first()
 if not r or not r['outgoing_record_id']:return None
 if lock:await db.execute(text('SELECT pg_advisory_xact_lock(:key)'),{'key':PF_BALANCE_LOCK})
 origin=(await db.execute(text('SELECT id,status,pelanggan_id FROM outgoing_records WHERE id=:id'+(' FOR UPDATE'if lock else'')),{'id':r['outgoing_record_id']})).mappings().first()
 claim=(await db.execute(text('SELECT id,outgoing_record_id,timbangan_transaksi_id,muatan,status_pemeriksaan,wajib_manual,customer_return_id FROM retur_rincian WHERE id=:id'+(' FOR UPDATE'if lock else'')),{'id':r['id']})).mappings().first()
 if not origin or origin['status']!='selesai'or origin['pelanggan_id']!=t['pelanggan_id']or not claim or claim['outgoing_record_id']!=origin['id']or claim['timbangan_transaksi_id']!=t['id']or claim['customer_return_id']is not None or claim['status_pemeriksaan']not in('menunggu_timbang','sesuai','perlu_koreksi','calon_manual','tertahan'):return None
 if await db.scalar(text('SELECT EXISTS(SELECT 1 FROM customer_returns WHERE timbangan_transaksi_id=:id)'),{'id':t['id']}):return None
 rows=claim['muatan']
 if not isinstance(rows,list)or not 0<len(rows)<=1000:return None
 seen=set();items=[]
 for m in rows:
  if not isinstance(m,dict):return None
  iid=ident(m.get('outgoing_item_id'))
  if iid in seen or type(m.get('jumlah_karung'))is not int or m['jumlah_karung']!=0:return None
  seen.add(iid)
  item=(await db.execute(text('SELECT id,outgoing_record_id,item_type,product_sku_id,rice_quality_standard_id,jasa_id,jenis_byproduct,berat_kg FROM outgoing_items WHERE id=:id'),{'id':iid})).mappings().first()
  if not item or item['outgoing_record_id']!=origin['id']or item['item_type']!=m.get('item_type'):return None
  if any(m.get(k)!=item[col]for k,col in(('sku_id','product_sku_id'),('quality_id','rice_quality_standard_id'),('jasa_id','jasa_id'))):return None
  if item['jasa_id']is not None and await db.scalar(text('SELECT pelanggan_id FROM jasa WHERE id=:id'),{'id':item['jasa_id']})!=origin['pelanggan_id']:return None
  kind=item['item_type']
  if kind not in('byproduct_curah','fg_curah','finished_goods'):return None
  if kind=='byproduct_curah'and not item['jenis_byproduct']:return None
  if kind!='byproduct_curah'and(type(m.get('format_retur'))is not int or m['format_retur']!=2 or m.get('bentuk_stok')!='curah'):return None
  amount=number(m.get('berat_kg'));source=number(item['berat_kg'])
  if amount<=0 or amount>source:return None
  if number(m.get('tara_per_karung_kg','0'))!=0:return None
  items.append(dict(item_id=iid,kind=kind,byproduct=item['jenis_byproduct'],amount=str(amount),source=str(source)))
 # Reservation owner remains PF. Validate the same aggregate mass ceiling,
 # including pending claims and historical receipts not represented by claims.
 used={i:Decimal(0)for i in seen}
 for row in(await db.execute(text("SELECT muatan FROM retur_rincian WHERE outgoing_record_id=:id AND status_pemeriksaan IS DISTINCT FROM 'dibatalkan'"),{'id':origin['id']})).scalars():
  if not isinstance(row,list):return None
  for m in row:
   if not isinstance(m,dict):return None
   if m.get('outgoing_item_id')in seen:used[m['outgoing_item_id']]+=number(m.get('berat_kg'))
 legacy=(await db.execute(text("""SELECT i.outgoing_item_id,i.berat_total_kg FROM customer_return_items i
 WHERE i.outgoing_item_id=ANY(:ids) AND i.customer_return_id NOT IN
 (SELECT customer_return_id FROM retur_rincian WHERE outgoing_record_id=:origin AND status_pemeriksaan IS DISTINCT FROM 'dibatalkan' AND customer_return_id IS NOT NULL)"""),{'ids':list(seen),'origin':origin['id']})).all()
 for iid,weight in legacy:used[iid]+=number(weight)
 if any(used[i['item_id']]>Decimal(i['source'])for i in items):return None
 # Only opaque proof goes to the weighing form; no financial DTO or extra ACL.
 state=dict(contract=1,room=room.klaim(),actor=akun.akun_id,ticket=dict(t),origin=dict(origin),claim=dict(claim),items=items,used={str(k):str(v)for k,v in sorted(used.items())})
 return hashlib.sha256(json.dumps(state,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
async def read(db,kode,akun,*,lock=False):
 from app.timbangan.service import LayananError
 try:return await descriptor(db,kode,akun,lock=lock)
 except (ValueError,TypeError,KeyError,InvalidOperation,PermissionError,RuntimeError)as e:
  raise LayananError('Acuan retur curah belum sah. Periksa pengajuan di PadiFlow.')from e
async def prepare(db,kode,akun,muatan,proof):
 # Positive-container and temporary/unlinked paths retain their existing rules.
 if not aktif()or muatan is not None and any(m.jumlah_karung for m in muatan):return False
 done=await db.scalar(text('SELECT status_tiket FROM timbangan_transaksi WHERE kode=:code'),{'code':kode})
 if done=='SELESAI':return False # Native validates exact replay before the zero-bag gate.
 current=await read(db,kode,akun,lock=True)
 if current is None:
  if proof:
   from app.timbangan.service import LayananError
   raise LayananError('Acuan retur curah berubah atau tidak lagi aktif. Buka ulang formulir.')
  return False
 if not proof or current!=proof:
  from app.timbangan.service import LayananError
  raise LayananError('Acuan retur curah berubah. Buka ulang formulir sebelum menyimpan.')
 return True
