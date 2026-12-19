"""Queued manual internal transfer first weigh, with a validated route and atomic identity resolution.

One independent insert unit; never call Native after an ambiguous Rust POST.
"""
import base64,hashlib,hmac,json,os,time,re
from datetime import timedelta
from functools import wraps
from inspect import signature
from types import SimpleNamespace
from uuid import UUID
from urllib.parse import urlencode
import httpx
from fastapi.responses import JSONResponse
from sqlalchemy import text,Numeric,select
from app.config import settings
from app.timbangan import kiriman,logic,service,riwayat_rust as rr
from app.timbangan.db import sekarang,berzona
from app.timbangan.timbang_kedua.write.writer import AUTH_SQL,CONFIG_SQL,numeric,serial
from hmu_identitas.ruang_data import klaim_sesi
PATH='/timbangan/transfer/simpan-pertama'
FLAG='TERAFLOW_RUST_TRANSFER_SIMPAN'
def runtime_available():
 return (os.getenv(FLAG,'1')=='1'and rr._aktif()and rr._KLIEN is not None and rr._KUNCI is not None and rr._PROSES is not None and rr._PROSES.returncode is None and isinstance(rr._KEMAMPUAN,dict)and rr._KEMAMPUAN.get('first_transfer_manual_v1')is True and bool(klaim_sesi()))
IDENTITY_FLAG='TERAFLOW_RUST_TRANSFER_IDENTITAS'
def identity_available():
 return os.getenv(IDENTITY_FLAG,'1')=='1'and runtime_available()and rr._KEMAMPUAN.get('first_transfer_identity_v1')is True
async def identity_ready():
 from app.timbangan.barang_masuk.write import new_vehicle,driver_identity
 return identity_available()and new_vehicle.available()and await driver_identity.database_ready()
def proof(params):
 p={**klaim_sesi(),'actor':params['actor'],'role':params['role'],'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params};raw=base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=');sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=');return {'x-riwayat-proof':raw,'x-riwayat-signature':sig}
def entry(function):
 @wraps(function)
 async def wrapped(*args,**kw):
  db=kw['db']
  if runtime_available()and db.bind.dialect.name=='postgresql'and not db.in_transaction()and not db.new and not db.dirty and not db.deleted:
   response=await attempt(kw)
   if response is not None:return response
   if db.in_transaction():await db.rollback()
  return await function(*args,**kw)
 wrapped.__signature__=signature(function,eval_str=True);return wrapped
async def attempt(kw):
 request,db,actor=kw['request'],kw['db'],kw['akun'];form=await request.form()
 kind=str(kw['jenis_kode'])
 if kind!='TRANSFER'or request.url.path!='/timbangan/timbang/TRANSFER'or str(form.get('cara_timbang','DUA_KALI'))!='DUA_KALI':return None
 if str(form.get('lintasan_format',''))!='1':return None
 queued=bool(request.headers.get(kiriman.HEADER))
 from app.timbangan import mandiri_plain
 if not queued and not mandiri_plain.available('transfer'):return None
 if any(str(form.get(k,'')).strip()for k in ['kode','pihak_nama','supplier_id','pelanggan_id','jasa_id','pengiriman_pk_id','siklus_pengiriman_id','segel_siklus']):return None
 if actor.perangkat_kode and(not actor.perangkat_kode.isascii()or not all(c.isalnum()or c in '_-'for c in actor.perangkat_kode)):return None
 key=str(form.get('kunci',''))
 try:
  if str(UUID(key))!=key:return None
 except ValueError:return None
 def answer(data,status=200):
  response=JSONResponse(data,status_code=status)if queued else mandiri_plain.response(request,form,data,status)
  response.headers['X-TeraFlow-Transfer-First-Writer']='laravel-rust'
  if not queued:response.headers['X-TeraFlow-Plain-Mandiri-Writer']='laravel-rust'
  response.headers['Cache-Control']='no-store';return response
 if queued and request.headers.get(kiriman.HEADER)!=key:return answer({'tersimpan':False,'pesan':'Kunci formulir dan kiriman berbeda.'},409)
 if queued and request.headers.get('x-timbangan-akun')!=str(actor.id):return answer({'tersimpan':False,'pesan':'Akun kiriman berbeda. Masuk kembali dengan akun pembuatnya.'},403)
 from datetime import datetime
 cap=request.headers.get('x-timbangan-waktu','')if queued else ''
 try:
  stamp=datetime.fromisoformat(cap.replace('Z','+00:00'))if cap else None
  if stamp is not None and stamp.tzinfo is None:raise ValueError()
 except ValueError:return answer({'tersimpan':False,'pesan':'Waktu kiriman tidak sah.'},422)
 fp=hashlib.sha256(json.dumps([sorted(form.multi_items(),key=lambda p:p[0]),cap],ensure_ascii=False).encode()).hexdigest()
 await db.connection(execution_options={'isolation_level':'REPEATABLE READ'});await db.execute(text("SET LOCAL TIME ZONE 'UTC'"))
 from app.timbangan.models import TimbanganKiriman,TimbanganTransaksi,TimbanganJenis,TimbanganMuatan,TimbanganSopir,TimbanganSopirAlias,TimbanganKendaraan
 receipt=await db.get(TimbanganKiriman,key)
 if receipt is not None:
  if receipt.akun_id!=actor.id:return answer({'tersimpan':False,'pesan':'Kunci ini milik akun lain.'},403)
  if receipt.jalur!=request.url.path or receipt.sidik!=fp:return answer({'tersimpan':False,'pesan':'Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti.'},409)
  if receipt.jawaban:return answer(json.loads(receipt.jawaban))
  return answer({'tersimpan':False,'pesan':'Kiriman belum dikonfirmasi. Periksa status dengan kunci yang sama.'},503)
 if await service.ambil_kunci(db,key)is not None:return None # legacy canonical first-weigh comparator before dispatch
 row=await db.scalar(select(TimbanganJenis).where(TimbanganJenis.kode==kind))
 if row is None:return None
 from app.timbangan.barang_masuk.write.driver_identity import resolve as resolve_driver
 identity=await resolve_driver(db,str(form.get('nama_sopir','')).strip(),kind)
 if identity is None:return None
 driver_name=identity['name']
 try:plate=service._format_nopol(str(form.get('nomor_polisi','')).strip())
 except service.LayananError:return None
 vehicle=await db.scalar(select(TimbanganKendaraan).where(TimbanganKendaraan.nomor_polisi==plate))if plate else None
 new_vehicle=None
 if plate and vehicle is None:
  from app.timbangan.barang_masuk.write.new_vehicle import supported
  if not supported(kind,plate):return None
  new_vehicle={'nomor_polisi':plate}
 if (new_vehicle or identity['resolution']is not None)and not identity_available():return None
 rule=await service.aturan_untuk(db,kind)
 from .policy import rule_supported
 if not rule_supported(rule):return None
 from app.timbangan import lintasan_transfer
 try:route=await lintasan_transfer.baca(db,form.get('transfer_asal',''),form.get('transfer_tujuan',''))
 except lintasan_transfer.LintasanTidakSah:return None
 label=lintasan_transfer.teks(route)[:100]
 from app.timbangan.routes.pos import _angka,_karung,_waktu_operator
 try:
  data=service.InputTimbang(kunci=key,arah=logic.TRANSFER,jenis_kode=kind,cara_timbang='DUA_KALI',berat_kg=_angka(str(form.get('berat_kg',''))),pihak_nama=label,transfer_asal=str(form.get('transfer_asal','')),transfer_tujuan=str(form.get('transfer_tujuan','')),nomor_polisi=str(form.get('nomor_polisi','')).strip()or None,nama_sopir=driver_name,waktu_operator=_waktu_operator(str(form.get('waktu',''))),tara_lain_kg=_angka(str(form.get('tara_lain_kg','0'))),catatan=str(form.get('catatan','')).strip()or None,perangkat_kode=actor.perangkat_kode,dibuat_offline=request.headers.get('x-timbangan-luring')=='1',muatan=[service.InputMuatan(jenis_kode=kind,jumlah_karung=_karung(str(form.get('jumlah_karung','0'))),tara_per_karung_kg=_angka(str(form.get('tara_per_karung_kg','0'))),berat_acuan_kg=_angka(str(form.get('berat_acuan_kg','0'))),nomor_acuan=str(form.get('nomor_acuan','')).strip()or None)])
 except (service.LayananError,logic.ValidasiError):return None # Native queue retains its canonical parser error response before POST
 try:
  service._periksa_isian(data)
  if data.berat_kg<=0:raise service.LayananError('Berat timbang harus lebih dari 0 kg.')
  config=await service.setelan.semua(db)
  if data.waktu_operator and sekarang()-berzona(data.waktu_operator)>timedelta(hours=float(config['jam_mundur_maksimum'])):return None
  await service.pastikan_waktu_wajar(db,akun=actor,waktu=data.waktu_operator,label='Jam timbang pertama',ip=request.client.host if request.client else None)
  service._wajib_nopol(logic.TRANSFER,data.nomor_polisi,cara='DUA_KALI');service._wajib_sopir(driver_name,cara='DUA_KALI')
  if data.berat_kg>config['kapasitas_jembatan_kg']:raise service.LayananError(f"Melebihi kapasitas jembatan timbang ({config['kapasitas_jembatan_kg']:.0f} kg) — angka ini tidak mungkin.")
  service._wajib_pihak(logic.TRANSFER,punya_id=False,pihak_nama=label,jasa=False)
  service.periksa_muatan(data.muatan)
  now=sekarang();t=TimbanganTransaksi(kode='',kunci_kiriman=key,arah=logic.TRANSFER,jenis_kode=kind,cara_timbang='DUA_KALI',aturan_snapshot=json.dumps(rule.__dict__,ensure_ascii=False,default=str),jasa=False,jasa_id=None,pihak_nama=label,kendaraan_id=vehicle.id if vehicle else None,nomor_polisi=plate,nama_sopir=driver_name,tara_lain_kg=float(data.tara_lain_kg or 0),catatan=data.catatan,perangkat_kode=actor.perangkat_kode,dibuat_offline=bool(data.dibuat_offline),dikirim_pada=now,timbang1_kg=float(data.berat_kg),timbang1_waktu=data.waktu_operator or now,timbang1_waktu_sistem=now,timbang1_petugas_id=actor.id,dibuat_oleh_id=actor.id,status_tiket='TERBUKA',status_transaksi='AKTIF',terkunci=False,jumlah_revisi=0)
  service._pasang_pihak(t,logic.TRANSFER,None,jasa=False);t.lintasan_transfer=route;t.tanggal=t.timbang1_waktu.date();t.muatan=service._baris_muatan_baru(SimpleNamespace(muatan=[],arah=logic.TRANSFER),data.muatan)
  service._kosongkan_hasil(t)
 except(service.LayananError,logic.ValidasiError)as exc:return answer({'tersimpan':False,'pesan':str(exc)},422)
 def values(obj,columns):
  return {c.name:numeric(getattr(obj,c.name),c.type.scale)if isinstance(c.type,Numeric)and getattr(obj,c.name)is not None else serial(getattr(obj,c.name))for c in columns}
 ticket=values(t,[c for c in TimbanganTransaksi.__table__.columns if c.name not in ('id','kode','created_at','updated_at')]);cargo=[values(m,[c for c in TimbanganMuatan.__table__.columns if c.name not in ('id','transaksi_id')])for m in t.muatan]
 import dataclasses
 audit={'akun_id':actor.id,'akun_nama':actor.nama,'aksi':'SIMPAN_TIMBANG_1','entitas':'transaksi','ringkasan':f'{t.arah} {t.jenis_kode} {t.nomor_polisi or ""} {t.timbang1_kg:.0f} kg'.strip(),'nilai_sesudah':json.dumps({'timbang1_kg':float(t.timbang1_kg),'isian_awal':{'muatan':[dataclasses.asdict(m)for m in data.muatan],'pemilik':{k:getattr(t,k)for k in ('supplier_id','pelanggan_id','jasa','jasa_id')},'tara_lain_kg':data.tara_lain_kg,'catatan':data.catatan},'lintasan_transfer':route},ensure_ascii=False),'perangkat_kode':t.perangkat_kode,'ip':request.client.host if request.client else None}
 process={k:serial(v)for k,v in service._nilai_proses_bersama(t,actor.user_id).items()}
 kind_snapshot=await db.scalar(text('SELECT to_jsonb(j)::text FROM timbangan_jenis j WHERE kode=:kode'),{'kode':kind})
 plan={'action':'first','queued':queued,'actor':actor.id,'role':actor.role,'key':key,'path':request.url.path,'fingerprint':fp,'lock':int.from_bytes(hashlib.blake2b(key.encode(),digest_size=8,person=b'timbang1').digest(),'big',signed=True),'auth':json.loads(await db.scalar(text(AUTH_SQL),{'company':klaim_sesi()['company_id'],'actor':actor.id})),'config':json.loads(await db.scalar(text(CONFIG_SQL))),'supplier':None, 'vehicle':json.loads(await db.scalar(text('SELECT to_jsonb(v)::text FROM timbangan_kendaraan v WHERE id=:id'),{'id':vehicle.id}))if vehicle else None, 'catalog':None,'kind':json.loads(kind_snapshot)if kind_snapshot else None,'driver':identity['driver'],'driver_aliases':identity['aliases'],'ticket':ticket,'cargo':cargo,'audit':audit,'process':process,'series':{'prefix':f'TRF-{now:%Y%m%d}-{(actor.perangkat_kode or "P0")[:8].upper()}-','date':now.date().isoformat(),'device':(actor.perangkat_kode or 'P0')[:8].upper(),'timezone':settings.app_timezone}}
 if new_vehicle is not None:plan['new_vehicle']=new_vehicle
 if identity['resolution']is not None:plan['driver_resolution']=identity['resolution']
 plan['route_warehouses']=json.loads(await db.scalar(text("SELECT coalesce(jsonb_agg(to_jsonb(w) ORDER BY id),'[]'::jsonb)::text FROM warehouses w WHERE id=ANY(:ids)"),{'ids':[route['asal']['gudang_id'],route['tujuan']['gudang_id']]}))
 silo=route['tujuan']['silo_id'];plan['route_silo']=json.loads(await db.scalar(text('SELECT to_jsonb(s)::text FROM silos s WHERE id=:id'),{'id':silo}))if silo else None
 from app.timbangan.security import butuh_akun
 fresh=await butuh_akun(request)
 if fresh.id!=actor.id or fresh.role!=actor.role:return answer({'tersimpan':False,'pesan':'Sesi/hak akses berubah. Periksa sesi sebelum mengirim.'},403)
 if not queued:plan['plain_mandiri']='transfer'
 wire=json.dumps(plan,separators=(',',':'),allow_nan=False)
 if len(wire.encode())>131072:return None
 await db.rollback()
 try:
  response=await rr._KLIEN.post('/api/v1/transfer/simpan-pertama',json={'payload':wire},headers=proof({'actor':actor.id,'role':actor.role,'digest':hashlib.sha256(wire.encode()).hexdigest()}));result=response.json()
  if response.status_code==200 and isinstance(result,dict)and result.get('kunci')==key and result.get('tersimpan')is True:return answer(result)
  if response.status_code in (403,409,422)and isinstance(result,dict):return answer(result,response.status_code)
 except(httpx.HTTPError,ValueError,TypeError):pass
 return answer({'kunci':key,'tersimpan':False,'pesan':'Server belum mengonfirmasi penyimpanan. Periksa status/kirim ulang dengan kunci yang sama; jangan membuat kiriman pengganti.'},503)
