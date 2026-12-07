"""Read-model example on the owned fixture, no application writer or production."""
import asyncio,json
import common as C
from sqlalchemy import text
async def main():
 C.protect()
 async with C.Session() as db:
  assert not await db.scalar(text("SELECT 1 FROM outgoing_records WHERE kode='OUT-RUST-SYNTHETIC'"))
  k=await db.scalar(text('INSERT INTO kiriman_keluar(timbangan_transaksi_id) VALUES(4) RETURNING id'))
  p=await db.scalar(text('SELECT min(id) FROM pelanggan'));u=await db.scalar(text('SELECT min(id) FROM users'))
  o=await db.scalar(text("INSERT INTO outgoing_records(kode,tanggal,waktu,input_by,pelanggan_id,kiriman_id,status) VALUES('OUT-RUST-SYNTHETIC',CURRENT_DATE,CURRENT_TIMESTAMP,:u,:p,:k,'dimuat') RETURNING id"),dict(u=u,p=p,k=k))
  await db.execute(text("INSERT INTO outgoing_items(outgoing_record_id,item_type,berat_kg) VALUES(:o,'byproduct_curah',10.25),(:o,'byproduct_curah',20.50)"),dict(o=o))
  await db.commit()
 (C.ROOT/'evidence'/f'{C.tenant}-shipping.json').write_text(json.dumps(dict(ticket=4,customers=1,items=2,synthetic=True)))
 await C.close()
asyncio.run(main())
