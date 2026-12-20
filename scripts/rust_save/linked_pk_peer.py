"""Create owned vehicle journeys using exact PF188 services; loopback fixture only."""
import supplier_effective_peer as P
import os,json,asyncio,uuid
from pathlib import Path
from types import SimpleNamespace
from sqlalchemy import text
from app import database
from app.models import User,Warehouse
from hmu_core import PenempatanGudang
from tests.pg.test_permintaan_empat_langkah import pabrik
from app.services import permintaan_pk as M,pengiriman_pk as S
async def seed():
 async with database.SessionLocal()as db:
  w=await db.get(Warehouse,1);w.nama_gudang='Gudang 1 - Sintetis';db.add(Warehouse(id=2,nama_gudang='Gudang 2 - Sintetis',kode_fungsi='g2',aktif=True));await db.flush();db.add(PenempatanGudang(warehouse_id=2,company_id=int(os.environ['HMU_COMPANY_ID']),lokasi_pabrik_id=1));await db.commit()
 async with database.SessionLocal()as db:await db.execute(text("SELECT setval(pg_get_serial_sequence('users','id'),(SELECT max(id)FROM users))"));await db.commit()
 f=await pabrik.__wrapped__(database.SessionLocal,SimpleNamespace(id=1),SimpleNamespace(id=1))
 async with database.SessionLocal()as db:r=await M.minta(db,user=await db.get(User,f['op2']),kode_proses=f['lot'],berat=100);rid=r.id
 async with database.SessionLocal()as db:await S.setujui_banyak(db,user=await db.get(User,f['admin']),items=[dict(permintaan_id=rid,berat_kg='100',tujuan='ditumpuk')])
 rows=[]
 for _ in range(3):
  async with database.SessionLocal()as db:
   j=await S.buat(db,user=await db.get(User,f['op1']),items=[dict(permintaan_id=rid,berat_kg='30')],kunci=uuid.uuid4().hex,nomor_polisi='W 123 UJ',nama_sopir='Sopir sintetis',pakai_kendaraan=True)
   data=await S.rincian(db,j['id']);rows.append(data)
 Path(os.environ['LINKED_PK_FIXTURE']).write_text(json.dumps(rows,default=str))
 await database.engine.dispose()
if __name__=='__main__':
 if os.getenv('UJI_HTTP_FD'):
  from app.web.pengiriman_pk import router
  P.app.include_router(router)
  asyncio.run(P.main())
 else:asyncio.run(seed())
