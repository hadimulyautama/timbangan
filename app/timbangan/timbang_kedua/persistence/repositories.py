from app.timbangan import service
from .rust_reader import read as rust_read
async def read(db,actor,ident):
    result=await rust_read(actor,ident)
    if result is not None:return result[0],'laravel-rust-second/native-policy'
    return await service.ambil_transaksi(db,ident),'native'
