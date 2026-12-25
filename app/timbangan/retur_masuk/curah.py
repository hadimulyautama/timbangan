"""Gated Native exception for explicitly linked zero-container returns.

PadiFlow owns origin, balance and stock, and states them in its claim. This
module only reads that claim; it never receives stock.
"""
import hashlib,json,os
from sqlalchemy import text
from hmu_identitas.ruang_data import RuangData
FLAG='TERAFLOW_NATIVE_RETUR_MASUK_CURAH'
def aktif():return os.getenv(FLAG,'1')=='1'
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
 # PadiFlow menilai asal, jumlah, dan sisa returnya, lalu menyatakannya di
 # klaim. `sidik` muatannya ikut dibuktikan supaya perubahan tetap terlihat.
 if lock:await db.execute(text('SELECT id FROM timbangan_transaksi WHERE id=:id FOR UPDATE'),{'id':t['id']})
 k=await klaim_dao.klaim_hidup(db,t['id']);isi=k.rincian or{}if k else{}
 if not k or k.pemakai!='retur_pelanggan'or k.status!='dipegang'or isi.get('curah')is not True or not isi.get('pelanggan_id')or isi['pelanggan_id']!=t['pelanggan_id']:return None
 state=dict(contract=2,room=room.klaim(),actor=akun.akun_id,ticket=dict(t),claim=dict(kunci=k.kunci,rincian=isi))
 return hashlib.sha256(json.dumps(state,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
async def read(db,kode,akun,*,lock=False):
 from app.timbangan.service import LayananError
 try:return await descriptor(db,kode,akun,lock=lock)
 except (ValueError,TypeError,KeyError,PermissionError,RuntimeError)as e:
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
