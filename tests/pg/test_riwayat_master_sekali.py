"""Hilangkan bacaan master identik tanpa cache, ubah aturan, atau melepas lock."""
import json
import pytest
from sqlalchemy import event,text
from app.timbangan import service

pytestmark=pytest.mark.asyncio
KODE='hs_1234567890abcde'

def isi(nama='Hasil uji',aktif=True):
 return json.dumps(dict(kode=KODE,nama=nama,aktif=aktif,bentuk='karung',kg_karung=37))

@pytest.mark.parametrize('arah',[None,'MASUK','KELUAR'])
async def test_master_semua_sekali_dan_tetap_segar(mesin,arah):
 async with mesin() as db:
  await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),{'k':'jenis_hasil_samping:'+KODE,'v':isi()})
  await db.commit()
  calls=[]
  def query(conn,cursor,sql,*args):
   assert sql.startswith('SELECT')
   calls.append(sql)
  engine=mesin.kw['bind'].sync_engine
  event.listen(engine,'before_cursor_execute',query)
  try:
   rows=await service.daftar_jenis(db,arah=arah,hanya_aktif=False)
   assert sum("kunci LIKE 'jenis_hasil_samping:%'" in q for q in calls)==1
   assert sum('pg_advisory_xact_lock_shared(861274003)' in q for q in calls)==1
   assert any(r.kode.startswith(KODE.upper()) and r.nama=='Hasil uji' for r in rows)
  finally:event.remove(engine,'before_cursor_execute',query)
  # Penulis tetap tertahan oleh satu shared lock; tidak perlu lock kedua.
  async with mesin() as writer:
   assert await writer.scalar(text('SELECT pg_try_advisory_xact_lock(861274003)')) is False
  await db.commit()
  async with mesin() as writer:
   assert await writer.scalar(text('SELECT pg_try_advisory_xact_lock(861274003)')) is True
   await writer.execute(text('UPDATE setelan_pabrik SET nilai=:v WHERE kunci=:k'),{'v':isi('Nama setelah commit',False),'k':'jenis_hasil_samping:'+KODE})
   await writer.commit()
  # Sesi yang sama pun harus membaca ulang, tidak menyimpan cache hasil lama.
  fresh=await service.daftar_jenis(db,arah=arah,hanya_aktif=False)
  assert any(r.kode.startswith(KODE.upper()) and r.nama=='Nama setelah commit' for r in fresh)
  active=await service.daftar_jenis(db,arah=arah,hanya_aktif=True)
  assert not any(r.kode.startswith(KODE.upper()) for r in active)

async def test_tabel_master_tidak_ada_tetap_native(mesin):
 async with mesin() as db:
  await db.execute(text('DROP TABLE setelan_pabrik'));await db.commit()
  expected={r.kode for r in (await db.execute(service.select(service.TimbanganJenis))).scalars()}
  got=await service.daftar_jenis(db,hanya_aktif=False)
  assert {r.kode for r in got}==expected
