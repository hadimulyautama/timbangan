import os
from . import dao
class Detail:
    def __init__(self,actor,version=1):
        self.actor=actor
        self.version=2 if version==3 and os.getenv('TERAFLOW_REACT_DETAIL_PEMERIKSAAN','1')!='1' else version
        if self.version>=2 and os.getenv('TERAFLOW_REACT_DETAIL_TRUK','1')!='1':self.version=1
    async def metadata(self):return await dao.metadata()
    async def baca(self,ident):
        data=await dao.rust(ident,self.actor,self.version)
        reader='laravel-rust' if data is not None else 'native'
        if data is None:data=await dao.native(ident,self.version)
        return data,reader

class Pengiriman:
    async def baca(self,ident,actor):
        from .pengiriman_dao import baca
        return await baca(ident,actor)
    async def metadata(self):return await dao.metadata()

class Transfer:
    async def baca(self,ident):
        from .transfer_dao import baca
        return await baca(ident,self.actor)
    def __init__(self,actor):self.actor=actor
    async def metadata(self):return await dao.metadata()
