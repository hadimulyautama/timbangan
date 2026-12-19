"""Queued add one final reading and close on an open regular incoming PARTAI ticket.

Native calculation prepares a read-only plan. No fallback after dispatch.
"""
import base64, hashlib, hmac, json, os, time, math
from datetime import datetime, timedelta
from functools import wraps
from inspect import signature
from urllib.parse import urlencode
from uuid import UUID
import httpx
from fastapi.responses import JSONResponse
from sqlalchemy import Numeric, text
from app.timbangan import kiriman, logic, service, riwayat_rust as rr
from app.timbangan.db import sekarang, berzona
from app.timbangan.timbang_kedua.write.writer import AUTH_SQL, CONFIG_SQL, numeric, serial
from hmu_identitas.ruang_data import klaim_sesi
PATH='/timbangan/partai/tambah-selesai'
FLAG='TERAFLOW_RUST_PARTAI_TAMBAH_SELESAI'
SNAP_SQL="""SELECT jsonb_build_object('ticket',to_jsonb(t),
 'cargo',coalesce((SELECT jsonb_agg(to_jsonb(m) ORDER BY m.urutan,m.id) FROM timbangan_muatan m WHERE m.transaksi_id=t.id),'[]'::jsonb),
 'steps',coalesce((SELECT jsonb_agg(to_jsonb(s) ORDER BY s.urutan,s.id) FROM timbangan_penimbangan s WHERE s.transaksi_id=t.id),'[]'::jsonb))::text FROM timbangan_transaksi t WHERE id=:id"""

def runtime_available():
    return (os.getenv(FLAG,'1')=='1' and rr._aktif() and rr._KLIEN is not None
            and rr._KUNCI is not None and rr._PROSES is not None and rr._PROSES.returncode is None
            and isinstance(rr._KEMAMPUAN,dict) and rr._KEMAMPUAN.get('partai_add_finish_save_v1') is True and bool(klaim_sesi()))

def proof(params):
    p={**klaim_sesi(),'actor':params['actor'],'role':params['role'],'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params}
    raw=base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,raw.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    return {'x-riwayat-proof':raw,'x-riwayat-signature':sig}

def supported(t):
    from .writer import supported as append_supported
    if not append_supported(t) or not t.aturan_snapshot or t.timbang2_kg is not None:return False
    rule=service.aturan_dari_snapshot(t)
    return (rule is not None and rule.kode==t.jenis_kode and rule.arah=='MASUK'
            and all(math.isfinite(float(b.berat_kg)) and b.berat_kg>0 for b in t.penimbangan))

def entry(function):
    @wraps(function)
    async def wrapped(*args,**kw):
        db=kw['db']
        if runtime_available() and db.bind.dialect.name=='postgresql' and not db.in_transaction() and not db.new and not db.dirty and not db.deleted:
            response=await attempt(kw)
            if response is not None:return response
            if db.in_transaction():await db.rollback()
        return await function(*args,**kw)
    wrapped.__signature__=signature(function,eval_str=True)
    return wrapped

async def attempt(kw):
    request,db,actor,ident=kw['request'],kw['db'],kw['akun'],kw['transaksi_id']
    form=await request.form()
    if form.get('aksi','sementara')!='selesai':return None
    from .writer import batch_available
    reading_count=sum(bool(str(v).strip()) for v in form.getlist('berat_kg'))
    if reading_count<1 or (reading_count>1 and not batch_available()):return None
    if request.url.path!=f'/timbangan/partai/{ident}':return None
    queued=bool(request.headers.get(kiriman.HEADER))
    from . import plain as plain_transport
    if not queued and not plain_transport.transport_ready(kw,form,'add_finish'):return None
    key=str(form.get('kunci',''))
    try:
        if str(UUID(key))!=key:return None
    except ValueError:return None
    def answer(data,status=200):
        response=JSONResponse(data,status_code=status)if queued else plain_transport.response(request,form,data,status,ident)
        if not queued:response.headers['X-TeraFlow-Plain-Partai-Writer']='laravel-rust'
        if reading_count>1:response.headers['X-TeraFlow-Partai-Batch-Writer']='laravel-rust'
        response.headers['X-TeraFlow-Partai-Add-Finish-Writer']='laravel-rust';response.headers['Cache-Control']='no-store'
        return response
    if queued and request.headers.get(kiriman.HEADER)!=key:return answer({'tersimpan':False,'pesan':'Kunci formulir dan kiriman berbeda.'},409)
    if queued and request.headers.get('x-timbangan-akun')!=str(actor.id):return answer({'tersimpan':False,'pesan':'Akun kiriman berbeda. Masuk kembali dengan akun pembuatnya.'},403)
    cap=request.headers.get('x-timbangan-waktu','')if queued else ''
    try:
        stamp=datetime.fromisoformat(cap.replace('Z','+00:00')) if cap else None
        if stamp is not None and stamp.tzinfo is None:raise ValueError()
        when=berzona(stamp) if stamp else None
    except ValueError:return answer({'tersimpan':False,'pesan':'Waktu kiriman tidak sah.'},422)
    fp=hashlib.sha256(json.dumps([sorted(form.multi_items(),key=lambda p:p[0]),cap],ensure_ascii=False).encode()).hexdigest()
    await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
    from app.timbangan.models import TimbanganKiriman,TimbanganTransaksi,TimbanganMuatan,TimbanganPenimbangan
    receipt=await db.get(TimbanganKiriman,key)
    if receipt is not None:
        if receipt.akun_id!=actor.id:return answer({'tersimpan':False,'pesan':'Kunci ini milik akun lain.'},403)
        if receipt.jalur!=request.url.path or receipt.sidik!=fp:return answer({'tersimpan':False,'pesan':'Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti.'},409)
        if receipt.jawaban:return answer(json.loads(receipt.jawaban))
        return answer({'tersimpan':False,'pesan':'Kiriman belum dikonfirmasi. Periksa status dengan kunci yang sama.'},503)
    if not queued:
        invalid=await plain_transport.validate(db,request,actor,form,ident)
        if invalid is None:return None
        if invalid:return invalid
    await db.execute(text("SET LOCAL TIME ZONE 'UTC'"))
    t=await db.get(TimbanganTransaksi,ident)
    if t is None or not supported(t):return None
    if await db.scalar(text('SELECT EXISTS(SELECT 1 FROM timbangan_siklus_pengiriman WHERE transaksi_id=:id)'),{'id':ident}):return None
    # Plain legacy writes may have a row key but no receipt: leave their comparator Native.
    if any((b.kunci_baris or '').startswith(key) for b in t.penimbangan):return None
    from app.timbangan.routes.pos import _karung,_daftar_berat
    try:weights=_daftar_berat(form.getlist('berat_kg'))
    except logic.ValidasiError:return None
    if not weights:return None
    kg=weights[0]
    try:
        count=_karung(form.get('jumlah_karung',''))
        service.periksa_jumlah_karung([service.InputMuatan(jenis_kode=t.jenis_kode,jumlah_karung=count)],wajib=True)
        config=await service.setelan.semua(db)
        if when and sekarang()-berzona(when)>timedelta(hours=float(config['jam_mundur_maksimum'])):return None
        await service.pastikan_waktu_wajar(db,akun=actor,waktu=when,sesudah=t.timbang1_waktu,kode=t.kode,ip=request.client.host if request.client else None)
        if any(kg<=0 for kg in weights):raise service.LayananError('Berat timbang harus lebih dari 0 kg.')
        capacity=config['kapasitas_timbangan_kecil_kg']
        over=[kg for kg in weights if kg>capacity]
        if over:raise service.LayananError(f'{over[0]:g} kg melebihi kapasitas timbangan kecil ({capacity:g} kg) — periksa lagi angkanya.')
        clone=TimbanganTransaksi(**{c.name:getattr(t,c.name) for c in t.__table__.columns})
        clone.muatan=[TimbanganMuatan(**{c.name:getattr(m,c.name) for c in m.__table__.columns}) for m in t.muatan]
        clone.penimbangan=[TimbanganPenimbangan(**{c.name:getattr(b,c.name) for c in b.__table__.columns}) for b in t.penimbangan]
        now=sekarang();added=[]
        for i,kg in enumerate(weights):
            step=TimbanganPenimbangan(urutan=len(clone.penimbangan)+1,berat_kg=kg,waktu=when or now,petugas_id=actor.id,catatan=None,kunci_baris=key+f'#{i}')
            clone.penimbangan.append(step);added.append(step)
        service._jumlahkan_partai(clone);append_total=clone.timbang1_kg
        def values(step):return {c.name:numeric(getattr(step,c.name),c.type.scale) if isinstance(c.type,Numeric) and getattr(step,c.name) is not None else serial(getattr(step,c.name)) for c in TimbanganPenimbangan.__table__.columns if c.name not in ('id','transaksi_id','waktu_sistem')}
        row=values(added[0]);extra=[values(step) for step in added[1:]]
        # Native flushes every appended NUMERIC reading before final close, retaining raw grouped audit input.
        for step in added:step.berat_kg=float(numeric(step.berat_kg,3))
        load=service.muatan_partai_dengan_karung(clone,count)
        rule=service.aturan_dari_snapshot(t)
        service.periksa_jumlah_karung(load,wajib=not service.samping_curah(rule))
        service.periksa_muatan(load)
        clone.muatan=service._baris_muatan_baru(clone,load)
        cargo=[{c.name:numeric(getattr(m,c.name),c.type.scale) if isinstance(c.type,Numeric) and getattr(m,c.name) is not None else serial(getattr(m,c.name)) for c in TimbanganMuatan.__table__.columns if c.name not in ('id','transaksi_id')} for m in clone.muatan]
        service._jumlahkan_partai(clone)
        clone.berat_bermuatan_kg=clone.timbang1_kg;clone.berat_kosong_kg=None
        service._terapkan_hasil(clone,logic.hitung(aturan=rule,berat_bermuatan_kg=clone.timbang1_kg,berat_kosong_kg=None,muatan=service._baris_logic(clone.muatan),tara_lain_kg=clone.tara_lain_kg,kapasitas_kg=math.inf))
        now=sekarang();clone.timbang2_kg=None;clone.timbang2_waktu=when or now
        clone.timbang2_waktu_sistem=now;clone.timbang2_petugas_id=actor.id;clone.status_tiket='SELESAI';clone.tanggal=clone.timbang2_waktu.date()
    except (service.LayananError,logic.ValidasiError) as exc:return answer({'tersimpan':False,'pesan':str(exc)},422)
    columns=['timbang1_kg','berat_bermuatan_kg','berat_kosong_kg','netto_timbangan_kg','jumlah_karung','total_tara_kg','berat_barang_kg','berat_acuan_kg','selisih_kg','selisih_persen','batas_bawah_kg','batas_atas_kg','status_kontrol','keterangan','timbang2_kg','timbang2_waktu','timbang2_waktu_sistem','timbang2_petugas_id','status_tiket','tanggal']
    updates={k:numeric(getattr(clone,k),t.__table__.columns[k].type.scale) if isinstance(t.__table__.columns[k].type,Numeric) and getattr(clone,k) is not None else serial(getattr(clone,k)) for k in columns}
    creator=await db.scalar(text('SELECT user_id FROM timbangan_akun WHERE id=:id'),{'id':t.dibuat_oleh_id}) if t.dibuat_oleh_id else None
    process={k:serial(v) for k,v in service._nilai_proses_bersama(clone,creator).items()}
    message='Timbangan selesai.'
    audit={'akun_id':actor.id,'akun_nama':actor.nama,'aksi':'SELESAI_PARTAI','entitas':'transaksi','entitas_id':t.kode,'ringkasan':f'{len(clone.penimbangan)} kali timbang → {clone.timbang1_kg:g} kg','nilai_sesudah':json.dumps({'total_kg':float(clone.timbang1_kg),'jumlah_baris':len(clone.penimbangan)},ensure_ascii=False),'perangkat_kode':t.perangkat_kode,'ip':request.client.host if request.client else None}
    append_audit={**audit,'aksi':'TAMBAH_PENIMBANGAN','ringkasan':f'+{" + ".join(f"{kg:g}" for kg in weights)} kg → total {append_total:g} kg ({len(clone.penimbangan)} baris)','nilai_sesudah':json.dumps({'berat_kg':weights,'total_kg':float(append_total)},ensure_ascii=False)}
    plan={'action':'add_finish','queued':queued,'actor':actor.id,'role':actor.role,'id':ident,'key':key,'path':request.url.path,'fingerprint':fp,'snapshot':json.loads(await db.scalar(text(SNAP_SQL),{'id':ident})),'auth':json.loads(await db.scalar(text(AUTH_SQL),{'company':klaim_sesi()['company_id'],'actor':actor.id})),'config':json.loads(await db.scalar(text(CONFIG_SQL))),'updates':updates,'cargo':cargo,'step':row,'append_audit':append_audit,'audit':audit,'process':process,'answer':{'kunci':key,'tersimpan':True,'peringatan':False,'pesan':message,'tujuan':f'/timbangan/transaksi/{ident}?'+urlencode({'ok':message})}}
    if extra:plan.update(batch=True,extra_steps=extra)
    from app.timbangan.security import butuh_akun
    fresh=await butuh_akun(request)
    if fresh.id!=actor.id or fresh.role!=actor.role:return answer({'tersimpan':False,'pesan':'Sesi/hak akses berubah. Periksa sesi sebelum mengirim.'},403)
    if not queued:plan['plain_partai']=True
    wire=json.dumps(plan,separators=(',',':'),allow_nan=False)
    if len(wire.encode())>131072:return None
    await db.rollback()
    try:
        response=await rr._KLIEN.post('/api/v1/partai/tambah-selesai',json={'payload':wire},headers=proof({'actor':actor.id,'role':actor.role,'digest':hashlib.sha256(wire.encode()).hexdigest()}))
        result=response.json()
        if response.status_code==200 and isinstance(result,dict) and result.get('kunci')==key and result.get('tersimpan') is True:return answer(result)
        if response.status_code in (403,409,422) and isinstance(result,dict):return answer(result,response.status_code)
    except (httpx.HTTPError,ValueError,TypeError):pass
    return answer({'kunci':key,'tersimpan':False,'pesan':'Server belum mengonfirmasi penyimpanan. Periksa status/kirim ulang dengan kunci yang sama; jangan membuat kiriman pengganti.'},503)
