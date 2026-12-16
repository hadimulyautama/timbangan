"""NEW paired proof: pinned PadiFlow app + real TeraFlow HTTP process/writer.

No counterpart SQL fixture replaces a Native write. Both schemas use their
actual migration runners. Only these two scenarios run; eight PF cases reused.
"""
import asyncio,os,json,re,socket,sys,time
from pathlib import Path
from uuid import uuid4
import pytest,httpx,uvicorn
from sqlalchemy import select,func,text
from app.main import app
from app.models import User,KirimanKeluar
from app.services import barang_keluar as bk
from app.models.siklus_timbang import SiklusTimbang,JejakSiklusTimbang
from hmu_identitas.model import Akun
from app.web import csrf
from tests.pg.test_barang_keluar import gudang,_stok,_perintah
from tests.pg.test_siklus_timbang_authority import world,start,confirm,bind,BASE
from tests.pg.test_siklus_operator import all_body
from tests.pg.formulir import cap_formulir
pytestmark=pytest.mark.asyncio
ROOT=Path(os.environ['TF_PAIR_ROOT']);TF=ROOT
CONTROL=ROOT/'evidence/pair/control'

def freeport():
 with socket.socket()as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def fields(s):return dict(re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"',s))

async def paired(pg,g,monkeypatch,bags=320):
 rec,pf,h,m=await world(pg,g,monkeypatch,bags=bags)
 async with pg()as db:
  assert (await db.execute(text('SHOW TimeZone'))).scalar_one()==os.environ['APP_TIMEZONE'],'Fixture connection profile differs from actual app/image'
 # Shared shipment with one recipient, preserving the same shipment ID for
 # both physical cycles in the second scenario.
 async with pg()as db:
  from app.models import OutgoingRecord
  shipment=KirimanKeluar(metode='armada',no_polisi='B 1234 XY');db.add(shipment);await db.flush();r=await db.get(OutgoingRecord,rec.rec.id);r.kiriman_id=shipment.id;await db.commit()
  aid=await db.scalar(select(Akun.id).where(Akun.user_id==g['adm']))
  from hmu_core import LokasiPabrik,PenempatanGudang
  site=LokasiPabrik(company_id=int(os.environ['HMU_COMPANY_ID']),kode='PAIR-SYNTHETIC',nama='Lokasi fixture pasangan');db.add(site);await db.flush()
  for wid in (await db.execute(text('SELECT id FROM warehouses'))).scalars():db.add(PenempatanGudang(warehouse_id=wid,lokasi_pabrik_id=site.id,company_id=int(os.environ['HMU_COMPANY_ID'])))
  await db.flush()
  from hmu_identitas.ruang_data import RuangData
  room=RuangData.lingkungan(wajib=True)
  await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai) VALUES ('ruang_data_perusahaan',:v) ON CONFLICT(kunci) DO UPDATE SET nilai=excluded.nilai"),{'v':json.dumps({**room.klaim(),'sesi_lama_sampai':room.sesi_lama_sampai})});await db.commit()
 CONTROL.mkdir(parents=True,exist_ok=True)
 for p in CONTROL.glob('*'):p.unlink()
 pfport=freeport();server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=pfport,log_level='error',lifespan='off'));task=asyncio.create_task(server.serve())
 while not server.started:await asyncio.sleep(.05)
 env={**os.environ,'DATABASE_URL':os.environ['UJI_PG_URL'],'PRODUKSI_API_URL':f'http://127.0.0.1:{pfport}','PRODUKSI_API_TOKEN':'synthetic-cycle-authority','TERAFLOW_SIKLUS_PENGIRIMAN_V2':'1','TIMBANGAN_SECRET_KEY':'synthetic-pair-native-only','PYTHONPATH':str(TF),'PATH':str(Path(os.environ['TF_PAIR_PY']).parent)+os.pathsep+os.environ.get('PATH',''),'TF_PAIR_PY':os.environ['TF_PAIR_PY'],'TF_PAIR_CONTROL':str(CONTROL),'TF_PAIR_ACTOR':str(aid),'TF_PAIR_PORT':str(freeport()),'PYTHONDONTWRITEBYTECODE':'1'}
 py=Path(os.environ['TF_PAIR_PY'])
 migration=await asyncio.create_subprocess_exec(str(py),'-m','scripts.siapkan_skema',cwd=TF,env=env,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE);out,err=await migration.communicate()
 if migration.returncode!=0:
  server.should_exit=True;await task;await pf.aclose()
  raise AssertionError((out.decode()[-1000:],err.decode()[-5000:]))
 (ROOT/'evidence/pair/native-migration.log').write_bytes(out+err)
 log=(ROOT/'evidence/pair/native-server.log').open('ab')
 proc=await asyncio.create_subprocess_exec(str(py),str(Path(__file__).with_name('native_server.py')),cwd=TF,env=env,stdout=log,stderr=log)
 (CONTROL/'native.pid').write_text(str(proc.pid))
 origin=f"http://127.0.0.1:{env['TF_PAIR_PORT']}";native=httpx.AsyncClient(base_url=origin,follow_redirects=True,trust_env=False,timeout=40)
 try:
  for _ in range(150):
   assert proc.returncode is None,(ROOT/'evidence/pair/native-server.log').read_text()[-4500:]
   if(CONTROL/'session.json').exists():
    try:
     if(await native.get('/timbangan/')).status_code<500:break
    except httpx.HTTPError:pass
   await asyncio.sleep(.1)
  else:raise AssertionError('Native server readiness timeout')
  session=json.loads((CONTROL/'session.json').read_text());native.cookies.set(session['name'],session['value'])
  return rec,pf,h,m,native,session['profile'],proc,server,task,log
 except Exception:
  if proc.returncode is None:proc.terminate();await proc.wait()
  server.should_exit=True;await task;await native.aclose();await pf.aclose();log.close();raise

async def close(state):
 rec,pf,h,m,native,profile,proc,server,task,log=state
 await native.aclose();await pf.aclose();proc.terminate();await proc.wait();server.should_exit=True;await task;log.close()
 for p in CONTROL.glob('*'):p.unlink()
 CONTROL.rmdir()

async def tf_first(native,profile,cid):
 f=fields((await native.get('/timbangan/timbang/PENGIRIMAN',params=dict(siklus_pengiriman_id=cid))).text);assert f.get('segel_siklus'),f
 data=dict(kunci=f['kunci'],siklus_pengiriman_id=cid,segel_siklus=f['segel_siklus'],berat_kg='3780',nomor_polisi='B 1234 XY',nama_sopir='Sopir sintetik')
 r=await native.post('/timbangan/timbang/PENGIRIMAN',data=data,headers={'X-Timbangan-Kiriman':f['kunci'],'X-Timbangan-Akun':str(profile)});assert r.status_code==200 and r.json().get('tersimpan'),r.text
 match=re.search(r'/(?:tiket|transaksi)/(\d+)',r.json()['tujuan']);assert match,r.text
 return int(match[1]),data

async def tf_finish(native,profile,tid,weight):
 f=fields((await native.get(f'/timbangan/tiket/{tid}?mode=native')).text)
 body=dict(kunci=f['kunci'],berat_kg=str(weight),waktu=f['waktu'],aksi='selesai')
 p=await native.post(f'/timbangan/tiket/{tid}/pratinjau',data=body);assert p.status_code==200,p.text;body['cycle_proof']=p.json()['cycle_proof']
 r=await native.post(f'/timbangan/tiket/{tid}',data=body,headers={'X-Timbangan-Kiriman':f['kunci'],'X-Timbangan-Akun':str(profile)});assert r.status_code==200 and r.json()['tersimpan'],r.text
 return r.json()

async def tf_correction(native,tid):
 path=f'/timbangan/transaksi/{tid}/koreksi';f=fields((await native.get(path)).text)
 body=dict(versi=f['versi'],cycle_key=f['cycle_key'],perbarui_muatan='1',alasan='Acuan normatif8 ke10; bacaan fisik asli tetap')
 r=await native.post(path+'/pratinjau',data=body);assert r.status_code==200,r.text
 body['cycle_proof']=r.json()['cycle_proof'];assert body['cycle_proof'];return path,body

async def numbers(pg,tid):
 async with pg()as db:
  x=dict((await db.execute(text('SELECT id,kode,kunci_kiriman,tanggal,timbang1_kg,timbang2_kg,total_tara_kg,berat_barang_kg,berat_acuan_kg,selisih_kg,pengiriman_snapshot FROM timbangan_transaksi WHERE id=:id'),dict(id=tid))).mappings().one())
  x['history_rows']=(await db.execute(text('SELECT count(*) FROM timbangan_transaksi'))).scalar();x['correction_audits']=(await db.execute(text("SELECT count(*) FROM timbangan_audit WHERE aksi='KOREKSI'"))).scalar()
  return x

