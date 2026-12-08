import asyncio,json
import common_master as C
from sqlalchemy import select,text
from app.timbangan.models import TimbanganJenis
async def main():
 path=C.ROOT/'evidence'/('master-seed-'+C.tenant+'.json');assert not path.exists(),'Seed already recorded'
 C.protect()
 async with C.Session() as db:
  kind=await db.scalar(select(TimbanganJenis).where(TimbanganJenis.kode=='GABAH_KERING'))
  kind.nama='Gabah <aman> '+C.tenant;kind.sumber_tara='SAMPLING';kind.tara_bawaan_kg=.3333
  kind.tara_tetap_kg=.125;kind.ambang_nilai=.875;kind.ambang_investigasi_nilai=1.125
  broken=await db.scalar(select(TimbanganJenis).where(TimbanganJenis.kode=='BROKEN'))
  broken.tara_tetap_kg=3.125;broken.status='nonaktif'
  from dataclasses import asdict,replace
  from app.timbangan import logic
  for code in ('UJI_TIE_A','UJI_TIE_B'):
   db.add(TimbanganJenis(**asdict(replace(logic.JENIS_PETA['BEBAS'],kode=code,nama='Nama sama')),status='aktif',urutan=121))
  for code,name,active,shape in [('hs_fedcba987654321','Samping arsip '+C.tenant,False,'karung'),('bekatul','Bekatul é & <uji> '+C.tenant,True,'karung'),('hs_fffffffffffffff',' ',True,'curah')]:
   await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),dict(k='jenis_hasil_samping:'+code,v=json.dumps(dict(kode=code,nama=name,aktif=active,bentuk=shape))))
  # Pihak dipilih dari Kledo seperti kontrak aktif, tanpa mengirim formulir.
  await db.execute(text('UPDATE suppliers SET kledo_contact_id=1000+id WHERE kledo_contact_id IS NULL'))
  await db.execute(text('UPDATE pelanggan SET kledo_contact_id=2000+id WHERE kledo_contact_id IS NULL'))
  await db.commit()
 C.receipt(path.name,dict(snapshot=await C.snapshot(),canonical=True,production=False))
 await C.close()
asyncio.run(main())
