import asyncio,json
from datetime import datetime,timezone,timedelta
from decimal import Decimal
import common_antrean as C
from sqlalchemy import select,insert,text
from app.timbangan.models import TimbanganTransaksi,TimbanganPenimbangan
async def main():
 path=C.ROOT/'evidence'/f'{C.tenant}-partai-seed.json';assert not path.exists(),'Owned fixture already seeded'
 async with C.Session() as db:
  source=dict((await db.execute(select(TimbanganTransaksi.__table__).where(TimbanganTransaksi.id==5))).mappings().one())
  data=[]
  for i in range(85):
   row={k:v for k,v in source.items() if k not in ('id','kode','kunci_kiriman')}
   row.update(kode=f'PARTAI-{C.tenant}-{i:04}',pihak_nama=f'Pihak {C.tenant} {i}',supplier_id=None,pelanggan_id=None,lintasan_transfer=None,pengiriman_snapshot=None,pengiriman_pk_id=None,
              timbang1_kg=Decimal('50.125')+Decimal(i)/1000,timbang1_waktu=datetime(2026,12,8,3,tzinfo=timezone.utc)+timedelta(minutes=i//3),timbang1_waktu_sistem=datetime(2026,12,8,3,tzinfo=timezone.utc),created_at=datetime(2026,12,8,3,tzinfo=timezone.utc))
   data.append(row)
  ids=list(await db.scalars(insert(TimbanganTransaksi).returning(TimbanganTransaksi.id),data))
  await db.execute(insert(TimbanganPenimbangan),[dict(transaksi_id=i,urutan=1,berat_kg=Decimal('50.125'),waktu=datetime(2026,12,8,3,tzinfo=timezone.utc)) for i in ids])
  await db.commit()
 C.receipt(path.name,dict(added=len(ids),tie_groups=True,production=False))
 await C.close()
asyncio.run(main())
