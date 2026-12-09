from . import dao
class Detail:
    def __init__(self,actor):self.actor=actor
    async def metadata(self):return await dao.metadata()
    async def baca(self,ident):
        # A future Native domain change may require fields not in this DTO.
        # Use its entire old page until that contract has been reviewed.
        if not dao.sumber_cocok():return {'state':'native','ticket':None},'native'
        data=await dao.rust(ident,self.actor)
        reader='laravel-rust' if data is not None else 'native'
        if data is None:data=await dao.native(ident)
        return data,reader
