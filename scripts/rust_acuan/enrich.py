import asyncio,json
import common as C
from sqlalchemy import insert
from app.models import Supplier,Pelanggan
from app.timbangan.models import TimbanganKendaraan
async def main():
 path=C.ROOT/'evidence'/('enrich-'+C.tenant+'.json');assert not path.exists(),'Enrichment receipt exists'
 async with C.Session() as db:
  await db.execute(insert(Pelanggan),[dict(nama_pelanggan=C.tenant+' Kontak '+str(i),status='aktif') for i in range(1000)])
  db.add_all([Pelanggan(nama_pelanggan=C.tenant+' nonaktif ikut acuan',status='nonaktif'),Pelanggan(nama_pelanggan='RAHASIA DIHAPUS',deleted_at=C.database.now_local()),Supplier(nama_supplier='RAHASIA NONAKTIF',status='nonaktif'),Supplier(nama_supplier='RAHASIA DIHAPUS',status='aktif',deleted_at=C.database.now_local()),Pelanggan(nama_pelanggan=C.tenant+' <b>aman</b>',status='aktif')])
  db.add_all([TimbanganKendaraan(nomor_polisi=C.tenant+' 01',status='aktif'),TimbanganKendaraan(nomor_polisi='RAHASIA MATI',status='nonaktif')]);await db.commit()
 path.write_text(json.dumps(dict(added_customers=1003,production=False)))
 await C.close()
asyncio.run(main())
