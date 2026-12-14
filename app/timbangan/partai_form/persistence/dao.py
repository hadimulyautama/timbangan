"""Read models only. The existing routes remain the sole Partai writer."""
from uuid import uuid4
from app.timbangan import service,master_baca,logic

def snapshot(b):
    if b is None:return {'state':'missing','ticket':None}
    t=b.trx
    if t.cara_timbang!='PARTAI' or t.arah!='MASUK' or t.pengiriman_pk_id is not None or t.pengiriman_snapshot is not None or t.lintasan_transfer is not None:
        return {'state':'native','ticket':None}
    return {'state':'partai','ticket':dict(id=t.id,kode=t.kode,jenis_kode=t.jenis_kode,
        status_tiket=t.status_tiket,aturan_snapshot=t.aturan_snapshot,pihak=b.supplier_nama or t.pihak_nama or 'Pihak',
        total=str(t.timbang1_kg or 0),jumlah_karung=str(t.muatan[0].jumlah_karung) if t.muatan else '',
        langkah=[dict(urutan=p.urutan,berat_kg=str(p.berat_kg),waktu=p.waktu.isoformat() if p.waktu else None) for p in t.penimbangan])}

async def formulir(db,akun,kind=None,ident=None):
    if ident is not None:
        from .rust_reader import baca
        local=await baca(db,akun,ident)
        if local is not None:return local,'laravel-rust-partai/native-policy'
        return snapshot(await service.ambil_transaksi(db,ident)),'native'
    master=await master_baca.baca(db,akun)
    rule=master.aturan(kind) if master is not None else await service.aturan_untuk(db,kind)
    if rule.arah!=logic.MASUK:raise service.LayananError('Buka tampilan lama untuk arah partai ini.')
    frequent,others=await service.pihak_pilihan(db,rule.arah)
    name=service.nama_kolom_pihak(rule.arah)
    return dict(state='new',rule=rule,pihak=[dict(id=str(p.id),nama=getattr(p,name),kelompok=group)
        for rows,group in ((frequent,'Sering datang'),(others,'Lainnya')) for p in rows]),('laravel-rust-master/native-policy' if master is not None else 'native')

def key():return str(uuid4())
