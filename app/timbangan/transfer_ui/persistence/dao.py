"""Display read only. Native owns location validity, tara and official numbering."""
from uuid import uuid4
from app.timbangan import service,master_baca,sopir,logic,setelan,lintasan_transfer
from app.timbangan.db import sekarang
async def formulir(db,akun,kind):
    from .rust_reader import baca
    local=await baca(db,akun) if kind is not None else None
    master=await master_baca.baca(db,akun)
    settings=await setelan.semua(db)
    if kind is None:
        rows=master.daftar(arah=logic.TRANSFER) if master is not None else await service.daftar_jenis(db,arah=logic.TRANSFER)
        rules=master.peta if master is not None else await service.peta_aturan(db)
        return dict(choices=[dict(kode=j.kode,nama=j.nama,rule=rules.get(j.kode)) for j in rows if j.arah==logic.TRANSFER],settings=settings),('laravel-rust-master/native' if master is not None else 'native')
    rule=master.aturan(kind) if master is not None else await service.aturan_untuk(db,kind)
    if rule.arah!=logic.TRANSFER:raise service.LayananError('Halaman ini hanya untuk Transfer Internal.')
    rust_used=local is not None
    tara=master.tara[rule.kode] if master is not None else (await service.tara_disarankan(db,supplier_id=None,aturan=rule))[0]
    locations=await lintasan_transfer.pilihan(db)
    if local is None:
        local=dict(kode=await service.kode_baru(db,akun,logic.TRANSFER),kunci=str(uuid4()),waktu=sekarang(),kendaraan=[dict(nomor_polisi=k.nomor_polisi,sopir_terakhir=k.sopir_terakhir) for k in await service.kendaraan_pilihan(db)],sopir=await sopir.daftar_pilihan(db))
    return dict(**local,settings=settings,rule=rule,tara=tara,frequent=[],others=[],locations=locations),('laravel-rust-local/native-policy' if rust_used else ('laravel-rust-master/native' if master is not None else 'native'))
