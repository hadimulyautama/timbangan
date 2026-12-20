"""Owned fixture seeding for PF188's unchanged GET binding authority."""
import supplier_effective_peer as P
import os,json,asyncio
from pathlib import Path
from uuid import UUID
from sqlalchemy import text
from app import database
from app.models.siklus_timbang import SiklusTimbang
from app.models import OutgoingRecord
async def seed():
 data=json.loads(Path(os.environ['SHIPPING_FIXTURE']).read_text())
 async with database.SessionLocal()as db:
  r=await db.get(OutgoingRecord,910);r.status='dimuat'
  for n,row in enumerate(data):db.add(SiklusTimbang(id=UUID(row['cycle']),company_id=int(os.environ['HMU_COMPANY_ID']),perintah_id=910,tiket_id=None if row.get('pending_admin')else row['ticket'],urutan=n+2,versi=1,status='menunggu_muatan',sidik_sumber='a'*64,dibuat_oleh=2))
  await db.commit()
 await database.engine.dispose()
if __name__=='__main__':asyncio.run(seed())
