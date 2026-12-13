from uuid import uuid4
from app.timbangan import service,master_baca,sopir,logic,setelan
from app.timbangan.db import sekarang

async def formulir(db,akun,kind):
    from .rust_reader import baca
    # Read the independent local projection before Native opens a transaction.
    # It is never returned until the canonical direction/session policy passes.
    local=await baca(db,akun) if kind is not None else None
    master=await master_baca.baca(db,akun)
    settings=await setelan.semua(db)
    if kind is None:
        rows=master.daftar(arah=logic.RETUR_MASUK) if master is not None else await service.daftar_jenis(db,arah=logic.RETUR_MASUK)
        rules=master.peta if master is not None else await service.peta_aturan(db)
        return dict(choices=[dict(kode=j.kode,nama=j.nama,rule=rules.get(j.kode)) for j in rows if j.arah==logic.RETUR_MASUK],settings=settings),('laravel-rust-master/native' if master is not None else 'native')
    rule=master.aturan(kind) if master is not None else await service.aturan_untuk(db,kind)
    if rule.arah!=logic.RETUR_MASUK:
        raise service.LayananError('Halaman ini hanya untuk Retur Masuk dari pelanggan.')
    rust_used=local is not None
    frequent,others=await service.pihak_pilihan(db,rule.arah)
    # Native posts supplier_id for this generic form, then maps by arah to
    # pelanggan_id. Never rename the POST field or duplicate that domain rule.
    if local is None:
        local=dict(kode=await service.kode_baru(db,akun,rule.arah),kunci=str(uuid4()),waktu=sekarang(),kendaraan=[dict(nomor_polisi=k.nomor_polisi,sopir_terakhir=k.sopir_terakhir) for k in await service.kendaraan_pilihan(db)],sopir=await sopir.daftar_pilihan(db))
    return dict(**local,settings=settings,rule=rule,tara=0,frequent=[dict(id=p.id,nama_supplier=p.nama_pelanggan) for p in frequent],others=[dict(id=p.id,nama_supplier=p.nama_pelanggan) for p in others]),('laravel-rust-local/native-policy' if rust_used else ('laravel-rust-master/native' if master is not None else 'native'))
