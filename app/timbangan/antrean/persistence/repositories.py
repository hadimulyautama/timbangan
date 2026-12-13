from . import dao
class Antrean:
    async def daftar(self,actor,f):
        data=await dao.rust(actor,f)
        reader='laravel-rust' if data is not None else 'native'
        if data is None:data=await dao.native(f)
        names=await dao.katalog()
        return data,reader,names


class Truk:
    async def daftar(self,actor,f,kegiatan=''):
        f.validasi()
        return await dao.daftar_truk(actor,f,kegiatan)
