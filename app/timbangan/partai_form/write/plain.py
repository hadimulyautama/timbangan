"""HTML Partai MASUK uses existing units and a Native-compatible receipt floor."""
import os,json,hmac
from functools import wraps
from inspect import signature
from hashlib import sha256
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from app.timbangan import kiriman,service,riwayat_rust as rr
from app.timbangan.barang_masuk.write import native_plain as n
from .writer import SNAP_SQL
FLAG='TERAFLOW_RUST_PLAIN_PARTAI'
NATIVE_FLAG='TERAFLOW_NATIVE_PLAIN_PARTAI_RECEIPT'
INTERNAL=('GABAH_BASAH','GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK')
def kind_supported(kind):
 from .create import external_kind
 return kind in INTERNAL or external_kind(kind)
def available(action):
 return(os.getenv(FLAG,'1')=='1'and os.getenv(NATIVE_FLAG,'1')=='1'and isinstance(rr._KEMAMPUAN,dict)and rr._KEMAMPUAN.get('partai_'+action+'_plain_v1')is True)
def ready():
 from . import create,writer,finish,add_finish
 return(all(available(a)for a in('create','append','finish','add_finish'))and all(f()for f in(create.runtime_available,create.variants_available,create.multi_available,create.direct_finish_available,create.external_available,writer.runtime_available,writer.batch_available,finish.runtime_available,add_finish.runtime_available)))
def native_status():return 'native-ready'if os.getenv(NATIVE_FLAG,'1')=='1'else'replay-only'
def transport_ready(kw,form,action):
 if not available(action):return False
 if action=='create':return first_scope(kw,form)
 return kw['request'].url.path==f"/timbangan/partai/{kw['transaksi_id']}"
def first_scope(kw,form):
 kind=str(kw['jenis_kode']);party=str(form.get('supplier_id',''))
 return(kind_supported(kind)and kw['request'].url.path==f'/timbangan/partai/{kind}/baru'and party.isdigit()and 0<int(party)<=2147483647
  and form.get('aksi','sementara')in('sementara','selesai')and not any(str(form.get(k,'')).strip()for k in('pihak_nama','kode','jasa','jasa_id','pelanggan_id','pengiriman_pk_id','siklus_pengiriman_id','segel_siklus','transfer_asal','transfer_tujuan','lintasan_format')))
def ticket_scope(snapshot):
 if not snapshot:return False
 t=snapshot['ticket'];cargo=snapshot['cargo'];steps=snapshot['steps']
 try:rule=json.loads(t['aturan_snapshot'])
 except(ValueError,TypeError):return False
 return(t['arah']=='MASUK'and t['cara_timbang']=='PARTAI'and kind_supported(t['jenis_kode'])and not t['jasa']and(t['supplier_id']or 0)>0
  and all(t.get(k)is None for k in('pelanggan_id','pihak_nama','jasa_id','pengiriman_pk_id','pengiriman_snapshot','lintasan_transfer','purchase_batch_id','pk_purchase_batch_id'))
  and len(cargo)==1 and cargo[0]['jenis_kode']==t['jenis_kode']and bool(steps)and [s['urutan']for s in steps]==list(range(1,len(steps)+1))
  and isinstance(rule,dict)and rule.get('kode')==t['jenis_kode']and rule.get('arah')=='MASUK')
async def snapshot(db,ident,lock=False):
 if lock:await db.execute(text('SELECT id FROM timbangan_transaksi WHERE id=:id FOR UPDATE'),{'id':ident})
 raw=await db.scalar(text(SNAP_SQL),{'id':ident});return json.loads(raw)if raw else None
def form_proof(s,actor,key,ident):
 if not ticket_scope(s):return None
 from app.timbangan.security import _kunci
 from hmu_identitas.ruang_data import klaim_sesi
 version=n._digest(s);room=klaim_sesi();data=json.dumps(['partai-native-v1',room,actor.id,actor.role,key,ident,version],sort_keys=True,separators=(',',':')).encode()
 return 'v1.'+version+'.'+hmac.new(_kunci(),data,sha256).hexdigest()
async def validate(db,request,actor,form,ident):
 s=await snapshot(db,ident)
 if not ticket_scope(s)or await n._linked(db,ident):return None
 supplied=str(form.get('native_receipt_proof',''));expected=form_proof(s,actor,str(form.get('kunci','')),ident)
 if not supplied:return response(request,form,{'pesan':'Formulir Partai lama belum dapat memastikan hasil kiriman sebelumnya. Periksa tiket dan hasil kiriman sebelumnya; jangan buat kunci pengganti.'},503,ident,retry=False)
 if not expected or not hmac.compare_digest(supplied,expected):return response(request,form,{'pesan':'Versi formulir/tiket berubah. Periksa tiket sebelum membuat aksi baru.'},409,ident)
 return False

def response(request,form,data,status=200,ident=None,*,retry=None):
 if status==200:return n._answer(data)
 if status==422:
  from app.timbangan.web import redirect
  return redirect(request.url.path.removeprefix('/timbangan'),err=data.get('pesan','Isian tidak sah.'))
 return n._hold(request,list(form.multi_items()),ident=ident,message=data.get('pesan'),status_code=status,retry=status==503 if retry is None else retry)

def _entry(stage):
 def decorate(function):
  @wraps(function)
  async def wrapped(*args,**kw):
   request,db,actor=kw['request'],kw['db'],kw['akun']
   if request.headers.get(kiriman.HEADER)or db.bind.dialect.name!='postgresql' or getattr(request.state,'native_plain_receipt_owned',False):return await function(*args,**kw)
   form=await request.form();key=str(form.get('kunci',''));ident=kw.get('transaksi_id')
   if not n._uuid(key)or form.get('aksi','sementara')not in('sementara','selesai')or(stage=='create'and not first_scope(kw,form)):return await function(*args,**kw)
   if db.in_transaction()or db.new or db.dirty or db.deleted:return response(request,form,{'pesan':'Penyimpanan sesi belum siap. Periksa status sebelum mengirim.'},503,ident,retry=False)
   fp=sha256(json.dumps([sorted(form.multi_items(),key=lambda p:p[0]),''],ensure_ascii=False).encode()).hexdigest()
   fields=list(form.multi_items());prior=getattr(request.state,'kiriman',None);owner=getattr(request.state,'native_plain_receipt_owned',False)
   try:
    item,error=await n._existing(db,key,actor,request.url.path,fp)
    if error:await db.rollback();return response(request,form,{'pesan':error[1]},error[0],ident)
    if item is not None:
     answer=json.loads(item.jawaban);await db.rollback();return n._answer(answer)
    s=None
    if stage=='create':
     rule=await service.aturan_untuk(db,str(kw['jenis_kode']))
     if rule.arah!='MASUK':await db.rollback();return await function(*args,**kw)
     old=(await db.execute(text('SELECT id,dibuat_oleh_id FROM timbangan_transaksi WHERE kunci_kiriman=:key'),{'key':key})).first()
     if old is not None:
      if old[1]!=actor.id:await db.rollback();return response(request,form,{'pesan':'Kunci tiket ini milik akun lain.'},403,retry=False)
      old=old[0]
      await db.rollback();return response(request,form,{'pesan':'Tiket kunci ini sudah ada tetapi hasil kiriman HTML lama belum dapat dibuktikan. Periksa tiket yang sama; jangan mengirim ulang atau membuat tiket pengganti.'},503,old,retry=False)
    else:
     s=await snapshot(db,ident)
     if not ticket_scope(s)or await n._linked(db,ident):await db.rollback();return await function(*args,**kw)
     invalid=await validate(db,request,actor,form,ident)
     if invalid:await db.rollback();return invalid
    if os.getenv(NATIVE_FLAG,'1')!='1':await db.rollback();return response(request,form,{'pesan':'Penyimpanan intent Partai baru sedang ditahan. Hasil yang sudah tersimpan tetap dapat diperiksa dengan identitas kiriman yang sama.'},503,ident)
    item,error=await n._reserve(db,key,actor,request.url.path,fp)
    if error:await db.rollback();return response(request,form,{'pesan':error[1]},error[0],ident)
    if item.jawaban:
     answer=json.loads(item.jawaban);await db.rollback();return n._answer(answer)
    if stage!='create':
     current=await snapshot(db,ident,lock=True)
     if current!=s or await n._linked(db,ident):await db.rollback();return response(request,form,{'pesan':'Tiket berubah sejak pemeriksaan Simpan. Periksa hasil kiriman dengan kunci semula.'},409,ident)
    from app.timbangan.security import butuh_akun
    fresh=await butuh_akun(request)
    if fresh.id!=actor.id or fresh.role!=actor.role:await db.rollback();return response(request,form,{'pesan':'Sesi/hak akses berubah. Periksa sesi sebelum mengirim.'},403,ident)
    request.state.kiriman=item;request.state.native_plain_receipt_owned=True
    z=await function(*args,**kw);answer=kiriman._hasil(z,key)
    if not answer['tersimpan']:await db.rollback();return z
    item.jawaban=json.dumps(answer,ensure_ascii=False);await n._commit(db)
    z.headers['Cache-Control']='no-store';z.headers['X-TeraFlow-Native-Plain-Receipt']='v1';return z
   except DBAPIError:
    await db.rollback();return response(request,form,{'pesan':'Server belum mengonfirmasi penyimpanan. Periksa hasil kiriman dengan identitas semula.'},503,ident)
   except Exception:await db.rollback();raise
   finally:request.state.kiriman=prior;request.state.native_plain_receipt_owned=owner
  wrapped.__signature__=signature(function,eval_str=True);return wrapped
 return decorate
create=_entry('create')
continue_entry=_entry('continue')
