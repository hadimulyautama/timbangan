"""Owned-loopback test server; never imported by product or production."""
import asyncio,os,json
from pathlib import Path
from datetime import timedelta
from sqlalchemy.engine import make_url
from sqlalchemy import select
from app import database
from app.timbangan import service,siklus_pengiriman as cycle,siklus_padiflow as peer
from app.timbangan.models import TimbanganAkun
from app.timbangan.security import buat_token_bersama,NAMA_COOKIE
from hmu_identitas.model import Akun
from fastapi import FastAPI
import uvicorn
from starlette.middleware.base import BaseHTTPMiddleware
u=make_url(os.environ['DATABASE_URL']);assert u.host=='127.0.0.1'and u.database.startswith('uji_tf_pair_')
root=Path(os.environ['TF_PAIR_CONTROL']);assert root.is_dir()
base=service.sekarang
service.sekarang=lambda:base()+timedelta(days=int((root/'day').read_text())if(root/'day').exists()else 0)
original=peer.ack
async def lose_ack_once(body,who):
 result=await original(body,who)
 flag=root/'lose-ack'
 if flag.exists()and result.get('selesai'):
  flag.unlink();raise cycle.klien_produksi.ProduksiTakTersedia('Synthetic response lost after REAL PadiFlow ACK commit')
 return result
peer.ack=lose_ack_once
async def main():
 async with database.SessionLocal()as db:
  a=await db.get(Akun,int(os.environ['TF_PAIR_ACTOR']));assert a and a.status=='aktif'
  t=await service.profil_untuk(db,a);t.perangkat_kode='PAIR';await db.commit();await service.pastikan_jenis(db)
  cookie=buat_token_bersama(a.id,versi=a.token_version)
  (root/'session.json').write_text(json.dumps(dict(name=NAMA_COOKIE,value=cookie,profile=t.id)))
 app=FastAPI();from app.timbangan.web import pasang;pasang(app)
 from app.timbangan import db as native_db
 from app.timbangan.routes import pos,transaksi
 native_db.sekarang=service.sekarang;native_db.hari_ini=lambda:service.sekarang().date();pos.sekarang=service.sekarang;pos.hari_ini=native_db.hari_ini
 if hasattr(transaksi,'sekarang'):transaksi.sekarang=service.sekarang
 class Flags(BaseHTTPMiddleware):
  async def dispatch(self,request,call_next):
   os.environ['TERAFLOW_SIKLUS_PENGIRIMAN_V2']='0' if (root/'flags-off').exists() else '1'
   return await call_next(request)
 app.add_middleware(Flags)
 await uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=int(os.environ['TF_PAIR_PORT']),log_level='error',lifespan='off')).serve()
asyncio.run(main())
