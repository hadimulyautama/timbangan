"""Jasa Timbang display reads; no numbering allocation, net weight or writer."""
from uuid import uuid4
from app.timbangan import service,master_baca,sopir,logic,setelan
from app.timbangan.db import sekarang

async def formulir(db,akun,kind):
    from .rust_reader import baca
    local=await baca(db,akun) if kind is not None else None
    master=await master_baca.baca(db,akun)
    settings=await setelan.semua(db)
    if kind is None:
        rows=master.daftar(arah=logic.BEBAS) if master is not None else await service.daftar_jenis(db,arah=logic.BEBAS)
        rules=master.peta if master is not None else await service.peta_aturan(db)
        return dict(choices=[dict(kode=j.kode,nama=j.nama,rule=rules.get(j.kode)) for j in rows if j.arah==logic.BEBAS],settings=settings),('laravel-rust-master/native' if master is not None else 'native')
    rule=master.aturan(kind) if master is not None else await service.aturan_untuk(db,kind)
    if rule.arah!=logic.BEBAS:
        raise service.LayananError('Halaman ini hanya untuk Jasa Timbang.')
    rust_used=local is not None
    frequent,others=await service.pihak_pilihan(db,logic.BEBAS)
    if local is None:
        local=dict(kode=await service.kode_baru(db,akun,logic.BEBAS),kunci=str(uuid4()),waktu=sekarang(),kendaraan=[dict(nomor_polisi=k.nomor_polisi,sopir_terakhir=k.sopir_terakhir) for k in await service.kendaraan_pilihan(db)],sopir=await sopir.daftar_pilihan(db))
    return dict(**local,settings=settings,rule=rule,tara=0,frequent=[dict(id=p.id,nama_supplier=getattr(p,service.nama_kolom_pihak(logic.BEBAS))) for p in frequent],others=[dict(id=p.id,nama_supplier=getattr(p,service.nama_kolom_pihak(logic.BEBAS))) for p in others]),('laravel-rust-local/native-policy' if rust_used else ('laravel-rust-master/native' if master is not None else 'native'))
