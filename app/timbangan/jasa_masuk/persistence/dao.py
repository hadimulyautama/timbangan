from uuid import uuid4
from app.timbangan import service,master_baca,sopir,logic,setelan
from app.timbangan.db import sekarang

async def formulir(db,akun,kind):
    from .rust_reader import baca
    local=await baca(db,akun)
    master=await master_baca.baca(db,akun)
    rule=master.aturan(kind) if master is not None else await service.aturan_untuk(db,kind)
    if not rule.boleh_jasa or rule.arah!=logic.MASUK:
        raise service.LayananError(f'{rule.nama} belum dibuka untuk jasa.')
    # Existing Native readers keep ownership of customer/order semantics. No
    # new direct Rust access to tables owned by PadiFlow is introduced.
    tara=master.tara[rule.kode] if master is not None else (await service.tara_disarankan(db,supplier_id=None,aturan=rule))[0]
    frequent,others=await service.pihak_pilihan(db,rule.arah,jasa=True)
    orders=await service.pesanan_jasa_semua_berjalan(db)
    reader='laravel-rust-local/native-policy' if local is not None else ('laravel-rust-master/native' if master is not None else 'native')
    if local is None:
        local=dict(kode=await service.kode_baru(db,akun,rule.arah),kunci=str(uuid4()),waktu=sekarang(),kendaraan=[dict(nomor_polisi=k.nomor_polisi,sopir_terakhir=k.sopir_terakhir) for k in await service.kendaraan_pilihan(db)],sopir=await sopir.daftar_pilihan(db))
    return dict(**local,settings=await setelan.semua(db),rule=rule,tara=tara,frequent=[dict(id=p.id,nama_supplier=p.nama_pelanggan) for p in frequent],others=[dict(id=p.id,nama_supplier=p.nama_pelanggan) for p in others],orders=orders),reader
