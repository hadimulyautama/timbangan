"""Pemakaian tiket di uji: lewat klaim, seperti PadiFlow yang sebenarnya."""
from app.timbangan.klaim.persistence.models import KlaimTiket
from app.timbangan.models import TimbanganTransaksi


async def pakai(db, tid, *, acuan, pemakai="penerimaan", status="tercatat", rincian=None):
    trx = await db.get(TimbanganTransaksi, tid)
    db.add(KlaimTiket(kunci=f"klaim-uji-{acuan}-{tid}", transaksi_id=tid, kode_tiket=trx.kode, pemakai=pemakai,
                      versi_tiket=1, status=status, acuan=acuan, rincian=rincian))
    await db.commit()
