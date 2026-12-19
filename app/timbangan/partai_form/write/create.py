"""Queued first reading or explicitly gated multi-reading batch on a regular incoming Partai ticket for explicitly supported built-in commodities.

One independent insert unit; never call Native after an ambiguous Rust POST.
"""
import base64,hashlib,hmac,json,os,time,math,re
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
PATH='/timbangan/partai/buat-sementara'
FLAG='TERAFLOW_RUST_PARTAI_BUAT'
VARIANTS=('GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK')
CATALOG_SQL="SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY kunci),'[]'::jsonb)::text FROM setelan_pabrik c WHERE kunci LIKE 'jenis_hasil_samping:%'"
def runtime_available():
 return (os.getenv(FLAG,'1')=='1'and rr._aktif()and rr._KLIEN is not None and rr._KUNCI is not None and rr._PROSES is not None and rr._PROSES.returncode is None and isinstance(rr._KEMAMPUAN,dict)and rr._KEMAMPUAN.get('partai_create_save_v1')is True and bool(klaim_sesi()))
def variants_available():
 return runtime_available() and os.getenv('TERAFLOW_RUST_PARTAI_BUAT_VARIAN','1')=='1' and rr._KEMAMPUAN.get('partai_create_regular_v2') is True
def multi_available():
 return runtime_available() and os.getenv('TERAFLOW_RUST_PARTAI_BUAT_MULTI','1')=='1' and rr._KEMAMPUAN.get('partai_create_multi_v1') is True
def direct_finish_available():
 return runtime_available() and os.getenv('TERAFLOW_RUST_PARTAI_BUAT_SELESAI','1')=='1' and rr._KEMAMPUAN.get('partai_create_finish_v1') is True
def external_kind(kind):
 return kind in ('MENIR_MASUK','BEKATUL_MASUK','REJECT_MASUK') or re.fullmatch(r'HS_[A-F0-9]{15}_MASUK',kind) is not None
def external_available():
 return variants_available() and os.getenv('TERAFLOW_RUST_PARTAI_BUAT_EKSTERNAL','1')=='1' and rr._KEMAMPUAN.get('partai_create_external_v1') is True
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
 external=external_kind(kind)
 if external:
  if not external_available():return None
 elif kind not in ('GABAH_BASAH',*VARIANTS) or (kind in VARIANTS and not variants_available()):return None
 action=form.get('aksi','sementara');finish=action=='selesai'
 if request.url.path!=f'/timbangan/partai/{kind}/baru' or action not in ('sementara','selesai') or (finish and not direct_finish_available()):return None
 count=sum(bool(str(v).strip()) for v in form.getlist('berat_kg'))
 if count<1 or (count>1 and not multi_available()) or str(form.get('pihak_nama','')).strip() or str(form.get('kode','')).strip():return None
 queued=bool(request.headers.get(kiriman.HEADER))
 from . import plain as plain_transport
 if not queued and not plain_transport.transport_ready(kw,form,'create'):return None
 if actor.perangkat_kode and(not actor.perangkat_kode.isascii()or not all(c.isalnum()or c in '_-'for c in actor.perangkat_kode)):return None
 party=str(form.get('supplier_id',''));key=str(form.get('kunci',''))
 if not party.isdigit()or int(party)<=0 or int(party)>2147483647:return None
 try:
  if str(UUID(key))!=key:return None
 except ValueError:return None
 def answer(data,status=200):
  response=JSONResponse(data,status_code=status)if queued else plain_transport.response(request,form,data,status)
  if not queued:response.headers['X-TeraFlow-Plain-Partai-Writer']='laravel-rust'
  response.headers['X-TeraFlow-Partai-Create-Writer']='laravel-rust';response.headers['Cache-Control']='no-store'
  if count>1:response.headers['X-TeraFlow-Partai-Multi-Writer']='laravel-rust'
  if finish:response.headers['X-TeraFlow-Partai-Direct-Finish-Writer']='laravel-rust'
  if external:response.headers['X-TeraFlow-Partai-External-Writer']='laravel-rust'
  return response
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
 from app.timbangan.models import TimbanganKiriman,TimbanganTransaksi,TimbanganJenis,TimbanganMuatan,TimbanganPenimbangan
 receipt=await db.get(TimbanganKiriman,key)
 if receipt is not None:
  if receipt.akun_id!=actor.id:return answer({'tersimpan':False,'pesan':'Kunci ini milik akun lain.'},403)
  if receipt.jalur!=request.url.path or receipt.sidik!=fp:return answer({'tersimpan':False,'pesan':'Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti.'},409)
  if receipt.jawaban:return answer(json.loads(receipt.jawaban))
  return answer({'tersimpan':False,'pesan':'Kiriman belum dikonfirmasi. Periksa status dengan kunci yang sama.'},503)
 if await service.ambil_kunci(db,key)is not None:return None # legacy canonical first-weigh comparator before dispatch
 row=await db.scalar(select(TimbanganJenis).where(TimbanganJenis.kode==kind))
 if row is None and not external:return None
 if external and kind not in await service._aturan_master_padiflow(db,aktif_saja=True):return None
 rule=await service.aturan_untuk(db,kind)
 if rule.kode!=kind or rule.arah!=logic.MASUK:return None
 from app.timbangan.routes.pos import _daftar_berat,_karung
 try:
  weights=_daftar_berat(form.getlist('berat_kg'))
  if not weights:return None
  data=service.InputTimbang(kunci=key,arah=logic.MASUK,jenis_kode=kind,cara_timbang='PARTAI',berat_kg=weights[0],supplier_id=int(party),waktu_operator=berzona(stamp) if stamp else None,perangkat_kode=actor.perangkat_kode,dibuat_offline=request.headers.get('x-timbangan-luring')=='1',muatan=[service.InputMuatan(jenis_kode=kind,jumlah_karung=_karung(str(form.get('jumlah_karung',''))))])
 except(service.LayananError,logic.ValidasiError):return None
 try:
  if finish:service.periksa_jumlah_karung(data.muatan,wajib=True)
  if data.berat_kg<=0:raise service.LayananError('Berat timbang harus lebih dari 0 kg.')
  service._periksa_isian(data)
  config=await service.setelan.semua(db)
  if data.waktu_operator and sekarang()-berzona(data.waktu_operator)>timedelta(hours=float(config['jam_mundur_maksimum'])):return None
  await service.pastikan_waktu_wajar(db,akun=actor,waktu=data.waktu_operator,label='Jam timbang pertama',ip=request.client.host if request.client else None)
  service._wajib_nopol(logic.MASUK,None,cara='PARTAI');service._wajib_sopir(None,cara='PARTAI')
  capacity=config['kapasitas_timbangan_kecil_kg']
  if data.berat_kg>capacity:raise service.LayananError(f'Melebihi kapasitas timbangan kecil ({capacity:g} kg) — periksa lagi angkanya.')
  if any(w<=0 for w in weights[1:]):raise service.LayananError('Berat timbang harus lebih dari 0 kg.')
  over=[w for w in weights[1:] if w>capacity]
  if over:raise service.LayananError(f'{over[0]:g} kg melebihi kapasitas timbangan kecil ({capacity:g} kg) — periksa lagi angkanya.')
  service._wajib_pihak(logic.MASUK,punya_id=True,pihak_nama=None,jasa=False)
  await service._periksa_kontak_kledo(db,data.supplier_id)
  now=sekarang();t=TimbanganTransaksi(kode='',kunci_kiriman=key,arah=logic.MASUK,jenis_kode=kind,cara_timbang='PARTAI',aturan_snapshot=json.dumps(rule.__dict__,ensure_ascii=False,default=str),jasa=False,jasa_id=None,pihak_nama=None,kendaraan_id=None,nomor_polisi=None,nama_sopir=None,tara_lain_kg=0,catatan=None,perangkat_kode=actor.perangkat_kode,dibuat_offline=bool(data.dibuat_offline),dikirim_pada=now,timbang1_kg=float(data.berat_kg),timbang1_waktu=data.waktu_operator or now,timbang1_waktu_sistem=now,timbang1_petugas_id=actor.id,dibuat_oleh_id=actor.id,status_tiket='TERBUKA',status_transaksi='AKTIF',terkunci=False,jumlah_revisi=0)
  service._pasang_pihak(t,logic.MASUK,data.supplier_id,jasa=False);t.tanggal=t.timbang1_waktu.date();t.muatan=service._baris_muatan_baru(SimpleNamespace(muatan=[],arah=logic.MASUK),data.muatan)
  service._kosongkan_hasil(t)
  step=TimbanganPenimbangan(urutan=1,berat_kg=float(data.berat_kg),waktu=t.timbang1_waktu,petugas_id=actor.id,catatan=None,kunci_baris=None)
 except(service.LayananError,logic.ValidasiError)as exc:return answer({'tersimpan':False,'pesan':str(exc)},422)
 def values(obj,columns):
  return {c.name:numeric(getattr(obj,c.name),c.type.scale)if isinstance(c.type,Numeric)and getattr(obj,c.name)is not None else serial(getattr(obj,c.name))for c in columns}
 ticket=values(t,[c for c in TimbanganTransaksi.__table__.columns if c.name not in ('id','kode','created_at','updated_at')]);cargo=[values(m,[c for c in TimbanganMuatan.__table__.columns if c.name not in ('id','transaksi_id')])for m in t.muatan]
 first=values(step,[c for c in TimbanganPenimbangan.__table__.columns if c.name not in ('id','transaksi_id','waktu_sistem')])
 import dataclasses
 audit={'akun_id':actor.id,'akun_nama':actor.nama,'aksi':'SIMPAN_TIMBANG_1','entitas':'transaksi','ringkasan':f'{t.arah} {t.jenis_kode} {t.nomor_polisi or ""} {t.timbang1_kg:.0f} kg'.strip(),'nilai_sesudah':json.dumps({'timbang1_kg':float(t.timbang1_kg),'isian_awal':{'muatan':[dataclasses.asdict(m)for m in data.muatan],'pemilik':{k:getattr(t,k)for k in ('supplier_id','pelanggan_id','jasa','jasa_id')},'tara_lain_kg':data.tara_lain_kg,'catatan':data.catatan}},ensure_ascii=False),'perangkat_kode':t.perangkat_kode,'ip':request.client.host if request.client else None}
 process={k:serial(v)for k,v in service._nilai_proses_bersama(t,actor.user_id).items()}
 master=await db.scalar(text('SELECT to_jsonb(p)::text FROM suppliers p WHERE id=:id'),{'id':data.supplier_id});kind_snapshot=await db.scalar(text('SELECT to_jsonb(j)::text FROM timbangan_jenis j WHERE kode=:kode'),{'kode':kind})
 plan={'action':'create','queued':queued,'actor':actor.id,'role':actor.role,'key':key,'path':request.url.path,'fingerprint':fp,'lock':int.from_bytes(hashlib.blake2b(key.encode(),digest_size=8,person=b'timbang1').digest(),'big',signed=True),'auth':json.loads(await db.scalar(text(AUTH_SQL),{'company':klaim_sesi()['company_id'],'actor':actor.id})),'config':json.loads(await db.scalar(text(CONFIG_SQL))),'supplier':json.loads(master),'kind':json.loads(kind_snapshot) if kind_snapshot is not None else None,'catalog':json.loads(await db.scalar(text(CATALOG_SQL))) if data.jenis_kode=='BROKEN_MASUK' or external else None,'ticket':ticket,'cargo':cargo,'step':first,'message':f'Tersimpan sementara. Total {float(ticket["timbang1_kg"]):g} kg.','query':urlencode({'ok':f'Tersimpan sementara. Total {float(ticket["timbang1_kg"]):g} kg.'}),'audit':audit,'process':process,'series':{'prefix':f'MSK-{now:%Y%m%d}-{(actor.perangkat_kode or "P0")[:8].upper()}-','date':now.date().isoformat(),'device':(actor.perangkat_kode or 'P0')[:8].upper(),'timezone':settings.app_timezone}}
 if len(weights)>1:
  # Native first-weigh flush/refresh precedes its grouped append: the first reading is stored-rounded.
  t.penimbangan=[TimbanganPenimbangan(urutan=1,berat_kg=float(first['berat_kg']),waktu=step.waktu,petugas_id=actor.id)]
  extra_now=sekarang();more=[]
  for i,kg in enumerate(weights[1:]):
   row=TimbanganPenimbangan(urutan=i+2,berat_kg=kg,waktu=data.waktu_operator or extra_now,petugas_id=actor.id,catatan=None,kunci_baris=f'{key}#{i}')
   t.penimbangan.append(row);more.append(values(row,[c for c in TimbanganPenimbangan.__table__.columns if c.name not in ('id','transaksi_id','waktu_sistem')]))
  service._jumlahkan_partai(t)
  append_audit={**audit,'aksi':'TAMBAH_PENIMBANGAN','ringkasan':f'+{" + ".join(f"{kg:g}" for kg in weights[1:])} kg → total {t.timbang1_kg:g} kg ({len(t.penimbangan)} baris)','nilai_sesudah':json.dumps({'berat_kg':weights[1:],'total_kg':float(t.timbang1_kg)},ensure_ascii=False)}
  append_process={k:serial(v)for k,v in service._nilai_proses_bersama(t,actor.user_id).items()}
  total=numeric(t.timbang1_kg,3);message=f'Tersimpan sementara. Total {float(total):g} kg.'
  plan.update(multi=True,extra_steps=more,total=total,append_audit=append_audit,append_process=append_process,message=message,query=urlencode({'ok':message}))
 if finish:
  # Native close refreshes all persisted NUMERIC readings after the first/grouped append flush.
  if len(weights)==1:t.penimbangan=[TimbanganPenimbangan(urutan=1,berat_kg=float(first['berat_kg']),waktu=step.waktu,petugas_id=actor.id)]
  for reading in t.penimbangan:reading.berat_kg=float(numeric(reading.berat_kg,3))
  load=service.muatan_partai_dengan_karung(t,data.muatan[0].jumlah_karung);rule=service.aturan_dari_snapshot(t)
  try:
   service.periksa_jumlah_karung(load,wajib=True);service.periksa_muatan(load);t.muatan=service._baris_muatan_baru(t,load)
   service._jumlahkan_partai(t);t.berat_bermuatan_kg=t.timbang1_kg;t.berat_kosong_kg=None
   service._terapkan_hasil(t,logic.hitung(aturan=rule,berat_bermuatan_kg=t.timbang1_kg,berat_kosong_kg=None,muatan=service._baris_logic(t.muatan),tara_lain_kg=t.tara_lain_kg,kapasitas_kg=math.inf))
  except(service.LayananError,logic.ValidasiError)as exc:return answer({'tersimpan':False,'pesan':str(exc)},422)
  final_now=sekarang();t.timbang2_kg=None;t.timbang2_waktu=data.waktu_operator or final_now;t.timbang2_waktu_sistem=final_now;t.timbang2_petugas_id=actor.id;t.status_tiket='SELESAI';t.tanggal=t.timbang2_waktu.date()
  columns=['timbang1_kg','berat_bermuatan_kg','berat_kosong_kg','netto_timbangan_kg','jumlah_karung','total_tara_kg','berat_barang_kg','berat_acuan_kg','selisih_kg','selisih_persen','batas_bawah_kg','batas_atas_kg','status_kontrol','keterangan','timbang2_kg','timbang2_waktu','timbang2_waktu_sistem','timbang2_petugas_id','status_tiket','tanggal']
  updates=values(t,[TimbanganTransaksi.__table__.columns[k]for k in columns]);final_cargo=[values(m,[c for c in TimbanganMuatan.__table__.columns if c.name not in ('id','transaksi_id')])for m in t.muatan]
  final_audit={**audit,'aksi':'SELESAI_PARTAI','ringkasan':f'{len(t.penimbangan)} kali timbang → {t.timbang1_kg:g} kg','nilai_sesudah':json.dumps({'total_kg':float(t.timbang1_kg),'jumlah_baris':len(t.penimbangan)},ensure_ascii=False)}
  final_process={k:serial(v)for k,v in service._nilai_proses_bersama(t,actor.user_id).items()};message='Timbangan selesai.'
  plan.update(finish=True,final_updates=updates,final_cargo=final_cargo,final_audit=final_audit,final_process=final_process,message=message,query=urlencode({'ok':message}))
 from app.timbangan.security import butuh_akun
 fresh=await butuh_akun(request)
 if fresh.id!=actor.id or fresh.role!=actor.role:return answer({'tersimpan':False,'pesan':'Sesi/hak akses berubah. Periksa sesi sebelum mengirim.'},403)
 if not queued:plan['plain_partai']=True
 wire=json.dumps(plan,separators=(',',':'),allow_nan=False)
 if len(wire.encode())>131072:return None
 await db.rollback()
 try:
  response=await rr._KLIEN.post('/api/v1/partai/buat-sementara',json={'payload':wire},headers=proof({'actor':actor.id,'role':actor.role,'digest':hashlib.sha256(wire.encode()).hexdigest()}));result=response.json()
  if response.status_code==200 and isinstance(result,dict)and result.get('kunci')==key and result.get('tersimpan')is True:return answer(result)
  if response.status_code in (403,409,422)and isinstance(result,dict):return answer(result,response.status_code)
 except(httpx.HTTPError,ValueError,TypeError):pass
 return answer({'kunci':key,'tersimpan':False,'pesan':'Server belum mengonfirmasi penyimpanan. Periksa status/kirim ulang dengan kunci yang sama; jangan membuat kiriman pengganti.'},503)
