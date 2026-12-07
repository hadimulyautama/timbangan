"""Native TF entry points and owned shared PostgreSQL fixture, no query interception."""
import os,sys,json,re,hashlib,asyncio,contextvars
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(os.environ['UJI_RUST_OUT']).resolve();SOURCE=Path(__file__).resolve().parents[2];BINARY=Path(os.environ['UJI_RUST_BINARY']).resolve()
tenant=sys.argv[1];assert tenant in ('tf_a','tf_b')
fixture=json.loads((ROOT/'private/fixture.json').read_text());cfg=fixture['tenants'][tenant];url=urlsplit(cfg['url']);assert url.scheme=='postgresql+asyncpg' and url.hostname=='127.0.0.1' and not url.query and url.port==fixture['port'] and url.path=='/uji_rust_'+tenant
os.environ.update(DATABASE_URL=cfg['url'],SECRET_KEY=cfg['secret'],TIMBANGAN_SECRET_KEY=cfg['secret'],HMU_COMPANY_ID=str(cfg['company']),HMU_RUANG_DATA=cfg['room'],HMU_SESI_LAMA_SAMPAI='0',APP_TIMEZONE='Asia/Jakarta',TERAFLOW_RUST_BIN=str(BINARY),TERAFLOW_RUST_PORT='19091',TERAFLOW_RUST_RIWAYAT='1',PRODUKSI_API_URL='',CONSOLE_WEBSITE_URL='',INTERNAL_API_TOKEN='')
sys.path.insert(0,str(SOURCE))
import httpx
from sqlalchemy import select,text,event
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
engine=create_async_engine(cfg['url'],pool_pre_ping=True,connect_args={'server_settings':{'timezone':'Asia/Jakarta'}})
Session=async_sessionmaker(engine,expire_on_commit=False)
from app import database
database.SessionLocal=Session
from app.timbangan.main import app
from app.timbangan import riwayat_rust as reader,security,service
from app.timbangan.models import TimbanganAkun
from hmu_identitas.ruang_data import pasang_pagar
queries=[]
page_queries=[]
PAGE=contextvars.ContextVar("page_read",default=False)
for route in app.routes:
 if getattr(route,"path",None)=="/timbangan/transaksi" and "GET" in getattr(route,"methods",[]):
  original=route.dependant.call
  async def page(*args,__original=original,**kwargs):
   token=PAGE.set(True)
   try:return await __original(*args,**kwargs)
   finally:PAGE.reset(token)
  route.dependant.call=page
@event.listens_for(engine.sync_engine,'before_cursor_execute')
def count(conn,cursor,statement,*args):
 queries.append(statement)
 if PAGE.get():page_queries.append(statement)
def protect():pasang_pagar(engine,wajib=True)
async def clients():
 async with Session() as db:accounts=list(await db.scalars(select(TimbanganAkun).order_by(TimbanganAkun.id)))
 return [(a,httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://uji',cookies={security.NAMA_COOKIE:security.buat_token(a.id)})) for a in accounts]
def canonical(response):
 body=re.sub(r'nonce="[^"]*"','nonce="[NONCE]"',response.text)
 return hashlib.sha256(body.encode()).hexdigest()
async def snapshot():
 async with Session() as db:
  names=list(await db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")));out={}
  for n in names:
   if n in ('hmu_usage_events','hmu_monitoring_sources'):continue
   assert re.fullmatch('[a-zA-Z0-9_]+',n)
   out[n]=tuple((await db.execute(text('SELECT count(*),md5(coalesce(string_agg(md5(row_to_json(x)::text),\'\' ORDER BY md5(row_to_json(x)::text)),\'\')) FROM "'+n+'" x'))).one())
  return out
async def close(pairs=()):
 for _,c in pairs:await c.aclose()
 await reader.tutup();await engine.dispose()
