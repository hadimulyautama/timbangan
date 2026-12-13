"""Existing Native lookup queries, physically kept in persistence."""
from sqlalchemy import select
from app.timbangan.models import TimbanganPemeriksaan,TimbanganTransaksi
async def pemeriksaan_pada(db,ids):
    return dict((await db.execute(select(TimbanganPemeriksaan.transaksi_id,TimbanganPemeriksaan.status)
        .where(TimbanganPemeriksaan.transaksi_id.in_(ids)).order_by(TimbanganPemeriksaan.id))).all())
async def pernah_tersimpan(db):
    return (await db.scalar(select(TimbanganTransaksi.id).limit(1))) is not None
