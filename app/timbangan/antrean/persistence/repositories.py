from . import dao
from app.timbangan.web import ARAH_LABEL
class Antrean:
    async def daftar(self,actor,f):
        data=await dao.rust(actor,f)
        reader='laravel-rust' if data is not None else 'native'
        if data is None:data=await dao.native(f)
        names=await dao.katalog()
        for row in data['baris']:
            row['jenis']=names.get(row['jenis_kode'],row['jenis_kode'])
            row['kegiatan']='Barang masuk jasa · Titipan jasa giling' if row['jasa'] else ARAH_LABEL.get(row['arah'],row['arah'].lower())
        return data,reader
