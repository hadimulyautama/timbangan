from uuid import uuid4
from app.timbangan import service,master_baca,sopir,logic
from app.timbangan.db import sekarang

async def formulir(db,akun):
    # A future local Rust bundle is decoded as a whole; no per-query HTTP hops.
    from .rust_reader import baca
    raw=await baca(db,akun)
    if raw is not None:return raw,'laravel-rust/native-policy'
    master=await master_baca.baca(db,akun)
    rule=master.aturan('PENGIRIMAN')if master is not None else await service.aturan_untuk(db,'PENGIRIMAN')
    if rule.arah!=logic.KELUAR:raise service.LayananError('Aturan Pengiriman belum tersedia.')
    return dict(rule=rule,kode=await service.kode_baru(db,akun,logic.KELUAR),kunci=str(uuid4()),waktu=sekarang(),kendaraan=[dict(nomor_polisi=k.nomor_polisi,sopir_terakhir=k.sopir_terakhir)for k in await service.kendaraan_pilihan(db)],sopir=await sopir.daftar_pilihan(db)),'laravel-rust-master/native'if master is not None else'native'
