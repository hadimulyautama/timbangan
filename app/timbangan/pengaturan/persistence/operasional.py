"""Adapter pembaca Native lokal existing, tidak memanggil peer atau writer."""
from ..business.operasional import Parameter
class NativeReader:
    def __init__(self,db):self.db=db
    async def parameters(self):
        # Lazy import menjaga komposisi route Native tanpa siklus saat startup.
        from app.timbangan.routes.master import _parameter_alat
        return [Parameter(**r) for r in await _parameter_alat(self.db)]
