from . import dao
class Detail:
    def __init__(self,actor):self.actor=actor
    async def metadata(self):return await dao.metadata()
    async def baca(self,ident):
        data=await dao.rust(ident,self.actor)
        reader='laravel-rust' if data is not None else 'native'
        if data is None:data=await dao.native(ident)
        return data,reader
