"""Read-only identity plan; only existing confirmed aliases may select a primary."""
import json,os
from sqlalchemy import text
from app.timbangan import riwayat_rust as rr
KINDS={'GABAH_BASAH','GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK','BEBAS','TRANSFER','RETUR_PELANGGAN','RETUR_SUPPLIER'}
FLAG='TERAFLOW_RUST_FIRST_DRIVER_IDENTITY'
ALIASES="SELECT coalesce(jsonb_agg(to_jsonb(a) ORDER BY kunci_nama),'[]'::jsonb)::text FROM timbangan_sopir_alias a WHERE kunci_nama=:key"
PRIVILEGE="SELECT has_table_privilege(current_user,'timbangan_sopir_alias','UPDATE,DELETE,TRUNCATE')"
def available():
 return os.getenv(FLAG,'1')=='1'and rr._aktif()and rr._KLIEN is not None and rr._KUNCI is not None and rr._PROSES is not None and rr._PROSES.returncode is None and isinstance(rr._KEMAMPUAN,dict)and rr._KEMAMPUAN.get('first_driver_identity_v1')is True
async def database_ready():
 if not available():return False
 from app.timbangan.db import sesi_db
 try:
  async with sesi_db()as db:return bool(await db.scalar(text(PRIVILEGE)))
 except Exception:return False
async def resolve(db,raw,kind,*,allow_external=False):
 from app.timbangan.sopir import normalisasi_nama,nama_pengganti
 if not raw or len(raw)>100 or '\x00'in raw or nama_pengganti(raw):return None
 name,key=normalisasi_nama(raw)
 if not name or len(name)>100 or len(key)>200:return None
 aliases=json.loads(await db.scalar(text(ALIASES),{'key':key}))
 target=aliases[0]['sopir_id']if aliases else None
 sql='SELECT to_jsonb(s)::text FROM timbangan_sopir s WHERE '+('id=:target'if target is not None else'kunci_nama=:key')
 row=await db.scalar(text(sql),{'target':target,'key':key});driver=json.loads(row)if row else None
 if driver and not aliases and driver['nama']==raw:return dict(name=driver['nama'],driver=driver,aliases=[],resolution=None)
 from app.timbangan.barang_masuk.write.first import external_kind
 if not(kind in KINDS or allow_external and external_kind(kind))or not available()or not await db.scalar(text(PRIVILEGE)):return None
 if aliases and driver is None:return None
 chosen=driver['nama']if driver else name
 if nama_pengganti(chosen)or len(chosen)>100:return None
 return dict(name=chosen,driver=driver,aliases=aliases,resolution=dict(mode='alias'if aliases else'stored'if driver else'new',name=name,key=key))
