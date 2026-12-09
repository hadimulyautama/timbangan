from . import dao
class Rekap:
    async def ringkasan(self,actor,f):
        data=await dao.rust(actor,f)
        if data is None:return {'ringkasan':await dao.native(f)},'native'
        return {'ringkasan':data},'laravel-rust'
    async def selisih(self,f):return await dao.daftar(f)
