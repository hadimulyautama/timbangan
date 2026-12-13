"""Presentation reads only; canonical master/services remain the owners."""
from uuid import uuid4
from app.timbangan import service, master_baca, sopir, logic
from app.timbangan.db import sekarang

async def pilihan(db, akun):
    master = await master_baca.baca(db, akun)
    rows = master.daftar(arah=logic.MASUK) if master is not None else await service.daftar_jenis(db, arah=logic.MASUK)
    rules = master.peta if master is not None else await service.peta_aturan(db)
    return [dict(kode=j.kode, nama=j.nama, rule=rules.get(j.kode)) for j in rows if j.arah == logic.MASUK], master

async def formulir(db, akun, kind):
    master = await master_baca.baca(db, akun)
    rule = master.aturan(kind) if master is not None else await service.aturan_untuk(db, kind)
    if rule.arah != logic.MASUK:
        raise service.LayananError('Halaman ini hanya untuk Barang Masuk reguler.')
    tara = master.tara[rule.kode] if master is not None else (await service.tara_disarankan(db, supplier_id=None, aturan=rule))[0]
    frequent, others = await service.pihak_pilihan(db, rule.arah)
    return dict(rule=rule, tara=tara, frequent=[dict(id=p.id,nama_supplier=p.nama_supplier) for p in frequent], others=[dict(id=p.id,nama_supplier=p.nama_supplier) for p in others],
                kode=await service.kode_baru(db, akun, rule.arah), kunci=str(uuid4()),
                kendaraan=[dict(nomor_polisi=k.nomor_polisi,sopir_terakhir=k.sopir_terakhir) for k in await service.kendaraan_pilihan(db)], sopir=await sopir.daftar_pilihan(db),
                waktu=sekarang()), master

async def detail(db, akun, ident, lihat=None):
    from sqlalchemy import select
    from app.timbangan.models import TimbanganCetak
    from app.timbangan import rincian_masuk
    from app.timbangan.detail.persistence.dao import serialize
    b=await service.ambil_transaksi(db, ident)
    if b is None:raise service.LayananError("Transaksi tidak ditemukan.")
    t=b.trx
    if (t.arah!='MASUK' or t.jasa or t.partai or t.status_tiket!='TERBUKA'
            or t.status_transaksi!='AKTIF' or t.pengiriman_snapshot is not None
            or t.lintasan_transfer is not None or t.pengiriman_pk_id is not None):
        return None
    inspection=await service.pemeriksaan_transaksi(db,ident)
    prints=list((await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id==ident).order_by(TimbanganCetak.urutan))).all())
    incoming=await rincian_masuk.baca(db,t,akun,inspection,prints,lihat=lihat)
    # Enriched/QC/inspection actions stay on their complete existing page.
    if inspection is not None or incoming.get('data',{} ) and incoming['data'].get('catatan'):
        return None
    ticket=serialize(t,b.pihak_tampil,prints)
    ticket['pemeriksaan']=None
    names={j.kode:j.nama for j in await service.daftar_jenis(db,hanya_aktif=False)}
    ticket['jenis']=names.get(t.jenis_kode,t.jenis_kode)
    lock=(await service.setelan.semua(db))['jam_kunci_otomatis']
    return dict(ticket=ticket,incoming={k:incoming[k] for k in ('status','label','pesan','aturan_tara')},lock=lock)
