"""Only canonical unlinked manual supplier returns; linked bulk stays Native."""
import math
from sqlalchemy import text
from app.timbangan import logic,service
KIND='RETUR_SUPPLIER'
def rule_supported(rule):return rule is not None and rule==logic.JENIS_PETA[KIND]
def ticket_supported(t):
 return(t.arah==logic.RETUR_KELUAR and t.jenis_kode==KIND and t.cara_timbang=='DUA_KALI'and not t.jasa and not t.terkunci and(t.supplier_id or 0)>0 and all(getattr(t,k)is None for k in ['pelanggan_id','jasa_id','pengiriman_pk_id','pengiriman_snapshot','lintasan_transfer','purchase_batch_id','pk_purchase_batch_id'])and t.timbang1_kg is not None and math.isfinite(float(t.timbang1_kg))and float(t.timbang1_kg)>0 and len(t.muatan)==1 and t.muatan[0].jenis_kode==KIND and rule_supported(service.aturan_dari_snapshot(t)))
async def linked(db,id):
 from app.timbangan.klaim.persistence import dao
 if await dao.klaim_hidup(db,id):return True
 if await db.scalar(text("SELECT to_regclass('retur_supplier') IS NOT NULL")):
  return bool(await db.scalar(text('SELECT EXISTS(SELECT 1 FROM retur_supplier WHERE timbangan_transaksi_id=:id OR penerimaan_tiket_id=:id)'),{'id':id}))
 return False
