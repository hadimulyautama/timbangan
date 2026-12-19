"""Native session/calculation -> signed plan -> one Rust PostgreSQL unit of work.

Fallback is a selection BEFORE dispatch only. Receipt keys and fingerprints use
exactly kiriman.py's wire contract, so old Native versions can replay them.
"""
import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps
from inspect import signature
from types import SimpleNamespace
from uuid import UUID

import httpx
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.timbangan import kiriman, logic, riwayat_rust as rr, service
from app.timbangan.web import redirect
from app.timbangan.db import sekarang, berzona
from hmu_identitas.ruang_data import klaim_sesi

PATH = '/timbangan/tiket/simpan-kedua-reguler'
# Shared SQL is static and scoped by the already authenticated actor, never a DB URL.
AUTH_SQL = """SELECT jsonb_build_object(
 'profile',to_jsonb(a)-'password_hash',
 'account',(SELECT to_jsonb(p)-'password_hash' FROM produksi_akun p WHERE p.id=a.akun_id),
 'user',(SELECT to_jsonb(u) FROM users u WHERE u.id=a.user_id),
 'membership',(SELECT coalesce(jsonb_agg(to_jsonb(m) ORDER BY m.user_id),'[]'::jsonb) FROM hmu_company_memberships m WHERE m.company_id=:company AND m.user_id=a.user_id),
 'product',(SELECT coalesce(jsonb_agg(to_jsonb(p) ORDER BY p.produk),'[]'::jsonb) FROM hmu_company_products p WHERE p.company_id=:company),
 'access',(SELECT coalesce(jsonb_agg(to_jsonb(p) ORDER BY p.produk),'[]'::jsonb) FROM hmu_member_products p WHERE p.company_id=:company AND p.user_id=a.user_id))::text
 FROM timbangan_akun a WHERE a.id=:actor"""
SNAP_SQL = """SELECT jsonb_build_object('ticket',to_jsonb(t),
 'cargo',coalesce((SELECT jsonb_agg(to_jsonb(m) ORDER BY m.urutan,m.id) FROM timbangan_muatan m WHERE m.transaksi_id=t.id),'[]'::jsonb))::text
 FROM timbangan_transaksi t WHERE t.id=:id"""
CONFIG_SQL = "SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY c.kunci),'[]'::jsonb)::text FROM timbangan_config c"

def runtime_available(action='selesai', *, jasa=False, bebas=False, transfer=False, retur=False, retur_keluar=False):
    modes={'selesai':('TERAFLOW_RUST_SIMPAN_KEDUA','second_regular_save_v1'),
           'sementara':('TERAFLOW_RUST_SIMPAN_SEMENTARA','second_regular_draft_v1')}
    if retur_keluar:
        if jasa or bebas or transfer or retur:return False
        modes={'sementara':('TERAFLOW_RUST_RETUR_KELUAR','second_return_outgoing_draft_v1'),'selesai':('TERAFLOW_RUST_RETUR_KELUAR','second_return_outgoing_save_v1')}
        if action not in modes:return False
        flag,capability=modes[action]
    elif retur:
        if jasa or bebas or transfer:return False
        modes={'sementara':('TERAFLOW_RUST_RETUR_MASUK','second_return_incoming_draft_v1'),'selesai':('TERAFLOW_RUST_RETUR_MASUK','second_return_incoming_save_v1')}
        if action not in modes:return False
        flag,capability=modes[action]
    elif transfer:
        if jasa or bebas:return False
        modes={'sementara':('TERAFLOW_RUST_TRANSFER_SIMPAN','second_transfer_manual_draft_v1'),
               'selesai':('TERAFLOW_RUST_TRANSFER_SIMPAN','second_transfer_manual_save_v1')}
        if action not in modes:return False
        flag,capability=modes[action]
    elif bebas:
        if jasa:return False
        modes={'sementara':('TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS','second_bebas_draft_v1'),
               'selesai':('TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS','second_bebas_save_v1')}
        if action not in modes:return False
        flag,capability=modes[action]
    elif jasa:
        modes={'selesai':('TERAFLOW_RUST_SIMPAN_KEDUA_JASA','second_jasa_save_v1'),
               'sementara':('TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA','second_jasa_draft_v1')}
        if action not in modes:return False
        flag,capability=modes[action]
    else:
        if action not in modes:return False
        flag,capability=modes[action]
    return (os.getenv(flag,'1') == '1' and rr._aktif()
            and rr._KLIEN is not None and rr._KUNCI is not None
            and rr._PROSES is not None and rr._PROSES.returncode is None
            and isinstance(rr._KEMAMPUAN,dict)
            and rr._KEMAMPUAN.get(capability) is True
            and bool(klaim_sesi()))

def plain_available():
    return (runtime_available('sementara') and os.getenv('TERAFLOW_RUST_PLAIN_INCOMING','1')=='1'
            and os.getenv('TERAFLOW_NATIVE_PLAIN_RECEIPT','1')=='1'
            and rr._KEMAMPUAN.get('second_regular_plain_draft_v1') is True)

def plain_external_available():
    return (runtime_available('sementara') and os.getenv('TERAFLOW_RUST_PLAIN_EXTERNAL_INCOMING','1')=='1'
            and os.getenv('TERAFLOW_NATIVE_PLAIN_RECEIPT','1')=='1'
            and os.getenv('TERAFLOW_NATIVE_PLAIN_EXTERNAL_RECEIPT','1')=='1'
            and rr._KEMAMPUAN.get('second_regular_plain_external_draft_v1') is True)

def plain_bebas_available(action='selesai'):
    from app.timbangan.jasa_timbang.write import plain
    return runtime_available(action,bebas=True) and plain.available('second_bebas_plain_v1')

def plain_mandiri_available(action='selesai',family=None):
    from app.timbangan import mandiri_plain
    families=(family,)if family else ('jasa','transfer')
    return any(mandiri_plain.available(f,'second') and runtime_available(action,**{f:True}) for f in families)

def plain_return_available(action='selesai',family=None):
    from app.timbangan.retur_masuk.write import plain
    families=(family,)if family else plain.FAMILIES
    return any(plain.available(f,'second')and runtime_available(action,**{('retur'if f=='return_incoming'else'retur_keluar'):True})for f in families)

def ready(db):
    return ((runtime_available() or runtime_available('sementara') or runtime_available('sementara',jasa=True) or runtime_available('selesai',jasa=True) or runtime_available('sementara',bebas=True) or runtime_available('selesai',bebas=True) or runtime_available('sementara',transfer=True) or runtime_available('selesai',transfer=True) or runtime_available('sementara',retur=True) or runtime_available('selesai',retur=True) or runtime_available('sementara',retur_keluar=True) or runtime_available('selesai',retur_keluar=True)) and db.bind.dialect.name == 'postgresql'
            and not db.in_transaction() and not db.new and not db.dirty and not db.deleted)

def supported(t, *, temporary=False):
    common=(t.cara_timbang=='DUA_KALI' and t.jasa_id is None
            and t.pengiriman_pk_id is None and t.pengiriman_snapshot is None
            and (t.arah==logic.TRANSFER or t.lintasan_transfer is None) and t.purchase_batch_id is None
            and t.pk_purchase_batch_id is None and bool(t.aturan_snapshot))
    if not common:return False
    if t.arah==logic.RETUR_KELUAR:
        from app.timbangan.retur_masuk.write.policy_outgoing import ticket_supported
        return ticket_supported(t)
    if t.arah==logic.RETUR_MASUK:
        from app.timbangan.retur_masuk.write.policy import ticket_supported
        return ticket_supported(t)
    if t.arah==logic.TRANSFER:
        from app.timbangan.transfer_ui.write.policy import ticket_supported
        return ticket_supported(t)
    if t.arah==logic.BEBAS:
        try:rule=json.loads(t.aturan_snapshot)
        except (ValueError,TypeError):return False
        return (t.jenis_kode=='BEBAS' and not t.jasa and t.supplier_id is None
                and (t.pelanggan_id is None or t.pelanggan_id>0) and isinstance(rule,dict)
                and rule.get('kode')=='BEBAS' and rule.get('arah')==logic.BEBAS
                and rule.get('sumber_tara')==logic.TARA_MANUAL and rule.get('acuan')==logic.ACUAN_TIDAK_ADA
                and rule.get('ambang_jenis')==logic.AMBANG_TIDAK_ADA)
    return (t.arah==logic.MASUK and ((not t.jasa and t.pelanggan_id is None) or
            (t.jasa and t.supplier_id is None and (t.pelanggan_id or 0)>0)))

def numeric(value, digits):
    # Match asyncpg's float -> exact binary Decimal -> PostgreSQL NUMERIC.
    return str(Decimal.from_float(float(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))

def serial(value):
    if isinstance(value, (datetime,)): return value.isoformat()
    if hasattr(value, 'isoformat'): return value.isoformat()
    return value

def proof(params):
    p = {**klaim_sesi(), 'actor':params['actor'], 'role':params['role'],
         'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params}
    encoded = base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=')
    sig = base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    return {'x-riwayat-proof':encoded,'x-riwayat-signature':sig}

def entry(function):
    @wraps(function)
    async def wrapped(*args, **kw):
        if ready(kw['db']):
            response = await attempt(kw)
            if response is not None: return response
            # Any read-only preflight is released before choosing the old writer.
            if kw['db'].in_transaction():await kw['db'].rollback()
        return await function(*args, **kw)
    wrapped.__signature__ = signature(function, eval_str=True)
    return wrapped

async def attempt(kw):
    request, db, actor = kw['request'], kw['db'], kw['akun']
    ident = kw['transaksi_id']
    form = await request.form()
    action=str(form.get('aksi','selesai'))
    if not (runtime_available(action) or runtime_available(action,jasa=True) or runtime_available(action,bebas=True) or runtime_available(action,transfer=True) or runtime_available(action,retur=True) or runtime_available(action,retur_keluar=True)):return None
    temporary=action=='sementara'
    # Old #67 can replay queued receipts; its plain temporary path cannot.
    plain=temporary and not request.headers.get(kiriman.HEADER)
    if plain and not(plain_available()or plain_external_available()or plain_bebas_available(action)or plain_mandiri_available(action)or plain_return_available(action)):return None
    if db.in_transaction() or db.new or db.dirty or db.deleted:return None
    # The plan and its comparison snapshot must describe the SAME DB view.
    await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
    native_form_snapshot=None
    if not request.headers.get(kiriman.HEADER):
        from app.timbangan.barang_masuk.write import native_plain
        # Compare the form in Native's DB timezone before the Rust UTC plan.
        native_form_snapshot=await native_plain._snapshot(db,ident)
    await db.execute(text("SET LOCAL TIME ZONE 'UTC'"))
    # Snapshot, header validation and plan are entirely before any write.
    t = await service.ambil_transaksi(db, ident)
    t = t.trx if t else None
    if not t or not supported(t,temporary=temporary): return None
    plain_bebas=not request.headers.get(kiriman.HEADER) and t.arah==logic.BEBAS
    from app.timbangan import mandiri_plain
    plain_mandiri=mandiri_plain.family_of(native_form_snapshot)if not request.headers.get(kiriman.HEADER)else None
    from app.timbangan.retur_masuk.write import plain as return_plain
    plain_return=return_plain.family_of(native_form_snapshot)if not request.headers.get(kiriman.HEADER)else None
    if plain_bebas or plain_mandiri or plain_return:plain=False
    plain_external=plain and not native_plain._regular(native_form_snapshot)
    if plain and (not native_plain._regular(native_form_snapshot,external=True)
                  or not(plain_external_available()if plain_external else plain_available())
                  or await native_plain._linked(db,ident)):return None
    if plain_bebas and (not plain_bebas_available(action) or not native_plain._free(native_form_snapshot) or await native_plain._linked(db,ident)):return None
    if plain_mandiri and (not plain_mandiri_available(action,plain_mandiri)or await native_plain._linked(db,ident)):return None
    if plain_return and(not plain_return_available(action,plain_return)or await native_plain._linked(db,ident)):return None
    # #69 only replays Jasa receipts on the queued transport.
    if (t.jasa or t.arah in (logic.BEBAS,logic.TRANSFER,logic.RETUR_MASUK,logic.RETUR_KELUAR)) and not request.headers.get(kiriman.HEADER) and not(plain_bebas or plain_mandiri or plain_return):return None
    if not runtime_available(action,jasa=bool(t.jasa),bebas=t.arah==logic.BEBAS,transfer=t.arah==logic.TRANSFER,retur=t.arah==logic.RETUR_MASUK,retur_keluar=t.arah==logic.RETUR_KELUAR):return None
    if await db.scalar(text('SELECT EXISTS(SELECT 1 FROM timbangan_siklus_pengiriman WHERE transaksi_id=:id)'),{'id':ident}): return None
    key = str(form.get('kunci',''))
    try:
        if str(UUID(key)) != key: return None # untouched legacy form -> Native
    except ValueError: return None
    queued = bool(request.headers.get(kiriman.HEADER))
    manual_transfer=t.arah==logic.TRANSFER
    customer_return=t.arah==logic.RETUR_MASUK
    supplier_return=t.arah==logic.RETUR_KELUAR
    def answer(data, status=200):
        if queued: response = JSONResponse(data, status_code=status)
        elif plain_return:response=return_plain.response(request,form,data,status,ident)
        elif plain_mandiri:response=mandiri_plain.response(request,form,data,status,ident)
        elif plain_bebas:
            from app.timbangan.jasa_timbang.write.plain import response as plain_response
            response=plain_response(request,form,data,status,ident)
        elif plain and status==200:response=native_plain._answer(data)
        elif plain and status!=200:
            response=native_plain._hold(request,list(form.multi_items()),message=data.get('pesan'),status_code=status,ident=ident,retry=status==503)
        else:
            response = redirect(f'/tiket/{ident}',err=data['pesan']) if status != 200 else redirect(f'/tiket/{ident}' if temporary else f'/transaksi/{ident}',ok=data['pesan'])
        response.headers['X-TeraFlow-Second-Writer']='laravel-rust'
        if plain:response.headers['X-TeraFlow-Plain-Incoming-Writer']='laravel-rust'
        if plain_external:response.headers['X-TeraFlow-Plain-External-Incoming-Writer']='laravel-rust'
        if plain_bebas:response.headers['X-TeraFlow-Plain-Bebas-Writer']='laravel-rust'
        if plain_mandiri:response.headers['X-TeraFlow-Plain-Mandiri-Writer']='laravel-rust'
        if plain_return:response.headers['X-TeraFlow-Plain-Return-Writer']='laravel-rust'
        if manual_transfer:response.headers['X-TeraFlow-Transfer-'+('Draft'if temporary else'Second')+'-Writer']='laravel-rust'
        if customer_return:response.headers['X-TeraFlow-Return-Incoming-'+('Draft'if temporary else'Second')+'-Writer']='laravel-rust'
        if supplier_return:response.headers['X-TeraFlow-Return-Outgoing-'+('Draft'if temporary else'Second')+'-Writer']='laravel-rust'
        response.headers['Cache-Control']='no-store'
        return response
    if queued and request.headers.get(kiriman.HEADER) != key:
        return answer({'tersimpan':False,'pesan':'Kunci formulir dan kiriman berbeda.'},409)
    if queued and request.headers.get('x-timbangan-akun') != str(actor.id):
        return answer({'tersimpan':False,'pesan':'Akun kiriman berbeda. Masuk kembali dengan akun pembuatnya.'},403)
    cap = request.headers.get('x-timbangan-waktu','') if queued else ''
    try:
        stamp=datetime.fromisoformat(cap.replace('Z','+00:00')) if cap else None
        if stamp is not None and stamp.tzinfo is None: raise ValueError()
    except ValueError:
        return answer({'tersimpan':False,'pesan':'Waktu kiriman tidak sah.'},422)
    raw=json.dumps([sorted(form.multi_items(),key=lambda p:p[0]),cap],ensure_ascii=False)
    fingerprint=hashlib.sha256(raw.encode()).hexdigest()
    # Canonical receipt is authoritative even if a completed ticket was edited later.
    from app.timbangan.models import TimbanganKiriman
    receipt=await db.get(TimbanganKiriman,key)
    if receipt is not None:
        if receipt.akun_id != actor.id:return answer({'tersimpan':False,'pesan':'Kunci ini milik akun lain.'},403)
        if receipt.jalur != request.url.path or receipt.sidik != fingerprint:
            return answer({'tersimpan':False,'pesan':'Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti.'},409)
        if receipt.jawaban:return answer(json.loads(receipt.jawaban))
        # Never send an unconfirmed reservation to a second writer.
        return answer({'tersimpan':False,'pesan':'Kiriman belum dikonfirmasi. Periksa status dengan kunci yang sama.'},503)
    if plain or plain_bebas or plain_mandiri or plain_return:
        supplied=str(form.get('native_receipt_proof',''))
        if supplied:
            expected=native_plain.form_proof(native_form_snapshot,actor,key,ident)
            if not expected or not hmac.compare_digest(supplied,expected):return answer({'tersimpan':False,'pesan':'Versi formulir/tiket berubah. Periksa tiket sebelum membuat aksi baru.'},409)
        elif native_form_snapshot['ticket']['timbang2_kg'] is not None:
            return native_plain._hold(request,list(form.multi_items()),ident=ident,retry=False,message='Formulir lama belum memiliki versi receipt yang dapat dibuktikan. Periksa hasil tiket; jangan membuat kiriman pengganti untuk konfirmasi yang belum pasti.')
    if t.status_tiket != 'TERBUKA' or t.status_transaksi != 'AKTIF':return None # Native canonical finished-ticket comparator
    if customer_return:
        from app.timbangan.retur_masuk.write.policy import linked
        if await linked(db,ident):return None # linked return belongs to existing Native integration path
    if supplier_return:
        from app.timbangan.retur_masuk.write.policy_outgoing import linked
        if await linked(db,ident):return None # authoritative bulk/linked return remains Native
    from app.timbangan.routes.pos import _angka, _waktu_operator, _muatan_form_kedua
    try:
        kg=_angka(str(form.get('berat_kg','')))
        service._batas_angka(kg,'Berat timbang',maksimum=1_000_000)
        if kg <= 0:raise service.LayananError('Berat timbang harus lebih dari 0 kg.')
        when=_waktu_operator(str(form.get('waktu','')))
        config=await service.setelan.semua(db)
        # Rare Admin backdating retains its existing Native audit path.
        if when and sekarang()-berzona(when)>timedelta(hours=float(config['jam_mundur_maksimum'])):return None
        await service.pastikan_waktu_wajar(db,akun=actor,waktu=when,sesudah=t.timbang1_waktu,label='Jam timbang kedua',kode=t.kode)
        load=None
        if customer_return or supplier_return:
            from app.timbangan.routes.pos import _karung
            old=t.muatan[0]
            load=[service.InputMuatan(jenis_kode=t.jenis_kode,jumlah_karung=_karung(str(form.get('jumlah_karung','')),old.jumlah_karung),tara_per_karung_kg=0,berat_acuan_kg=_angka(str(form.get('berat_acuan_kg','')),float(old.berat_acuan_kg)),nomor_acuan=str(form.get('nomor_acuan','')).strip()or old.nomor_acuan)]
            service.periksa_muatan(load)
        elif form.get('jumlah_karung') or form.get('berat_acuan_kg'):
            load=_muatan_form_kedua(t,**{k:str(form.get(k,'')) for k in ('jumlah_karung','tara_per_karung_kg','berat_acuan_kg','nomor_acuan')})
            service.periksa_muatan(load)
        service.periksa_jumlah_karung(load if load is not None else t.muatan,wajib=not temporary and not service.samping_curah(service.aturan_dari_snapshot(t)))
        rows=service._baris_muatan_baru(t,load) if load is not None else t.muatan
        now=sekarang()
        clone=SimpleNamespace(**{c.name:getattr(t,c.name) for c in t.__table__.columns})
        clone.muatan=rows
        clone.timbang2_kg=kg;clone.timbang2_waktu=when or now;clone.timbang2_waktu_sistem=now
        clone.timbang2_petugas_id=actor.id;clone.diubah_oleh_id=actor.id;clone.dikirim_pada=now;clone.tanggal=clone.timbang2_waktu.date()
        note=str(form.get('catatan','')).strip() or None
        if note is not None:clone.catatan=note
        if temporary:
            service._kosongkan_hasil(clone)
        else:
            gross,tare=service._bermuatan_dan_kosong(t.arah,float(t.timbang1_kg),kg)
            clone.berat_bermuatan_kg=gross;clone.berat_kosong_kg=tare
            service._terapkan_hasil(clone,logic.hitung(aturan=service.aturan_dari_snapshot(t),berat_bermuatan_kg=gross,berat_kosong_kg=tare,muatan=service._baris_logic(rows),tara_lain_kg=float(t.tara_lain_kg or 0),kapasitas_kg=config['kapasitas_jembatan_kg']))
            clone.status_tiket='SELESAI'
    except (service.LayananError,logic.ValidasiError) as exc:
        if plain:return None
        return answer({'tersimpan':False,'pesan':str(exc)},422)
    columns=['timbang2_kg','timbang2_waktu','timbang2_waktu_sistem','timbang2_petugas_id','diubah_oleh_id','dikirim_pada','tanggal','catatan','berat_bermuatan_kg','berat_kosong_kg','netto_timbangan_kg','jumlah_karung','total_tara_kg','berat_barang_kg','berat_acuan_kg','selisih_kg','selisih_persen','batas_bawah_kg','batas_atas_kg','status_kontrol','keterangan','status_tiket']
    from sqlalchemy import Numeric
    updates={k:(numeric(getattr(clone,k),t.__table__.columns[k].type.scale) if isinstance(t.__table__.columns[k].type,Numeric) and getattr(clone,k) is not None else serial(getattr(clone,k))) for k in columns}
    cargo=None
    if load is not None:
        cargo=[]
        from app.timbangan.models import TimbanganMuatan
        for row in rows:
            cargo.append({c.name:(numeric(getattr(row,c.name),c.type.scale) if isinstance(c.type,Numeric) else getattr(row,c.name)) for c in TimbanganMuatan.__table__.columns if c.name not in ('id','transaksi_id')})
    creator=await db.scalar(text('SELECT user_id FROM timbangan_akun WHERE id=:id'),{'id':t.dibuat_oleh_id}) if t.dibuat_oleh_id else None
    process=service._nilai_proses_bersama(clone,creator)
    process={k:serial(v) for k,v in process.items()}
    audit={'akun_id':actor.id,'akun_nama':actor.nama,'aksi':'SIMPAN_SEMENTARA' if temporary else 'SIMPAN_TIMBANG_2','entitas':'transaksi','entitas_id':t.kode,'ringkasan':f'{kg:.0f} kg disimpan, tiket tetap terbuka' if temporary else f'{kg:.0f} kg → selisih {clone.selisih_kg:+.0f} kg ({clone.status_kontrol})','nilai_sesudah':json.dumps({'timbang2_kg':kg} if temporary else {'timbang2_kg':kg,'selisih_kg':float(clone.selisih_kg),'status_kontrol':clone.status_kontrol},ensure_ascii=False),'perangkat_kode':t.perangkat_kode,'ip':request.client.host if request.client else None}
    company=klaim_sesi()['company_id']
    message='Tersimpan. Tiket masih terbuka — selesaikan setelah muatan dan timbang kedua sudah pasti.' if temporary else 'Timbangan selesai dan tersimpan.'
    from urllib.parse import urlencode
    destination=f'/timbangan/tiket/{ident}' if temporary else f'/timbangan/transaksi/{ident}'
    plan={'action':action,'queued':queued,'jasa':bool(t.jasa),'bebas':t.arah==logic.BEBAS,'id':ident,'key':key,'path':request.url.path,'fingerprint':fingerprint,'actor':actor.id,'role':actor.role,
          'snapshot':json.loads(await db.scalar(text(SNAP_SQL),{'id':ident})),
          'auth':json.loads(await db.scalar(text(AUTH_SQL),{'company':company,'actor':actor.id})),
          'config':json.loads(await db.scalar(text(CONFIG_SQL))),
          'updates':updates,'cargo':cargo,'process':process,'audit':audit,
          'inspection':not temporary and clone.status_kontrol in logic.STATUS_WAJIB_PERIKSA,
          'answer':{'kunci':key,'tersimpan':True,'peringatan':False,'pesan':message,'tujuan':destination+'?'+urlencode({'ok':message})}}
    if plain:plan['plain']=True
    if plain_bebas:plan['plain_bebas']=True
    if plain_mandiri:plan['plain_mandiri']=plain_mandiri
    if plain_return:plan['plain_return']=plain_return
    if plain_external:plan['plain_external']=True
    if t.arah==logic.RETUR_KELUAR:plan['retur_keluar']=True
    if t.arah==logic.RETUR_MASUK:plan['retur']=True
    if t.arah==logic.TRANSFER:plan['transfer']=True
    # Re-run the canonical session/product gate; Rust also compares its DB
    # snapshot so a later revocation cannot be hidden by plan preparation.
    from app.timbangan.security import butuh_akun
    fresh=await butuh_akun(request)
    if fresh.id!=actor.id or fresh.role!=actor.role:
        return answer({'tersimpan':False,'pesan':'Sesi/hak akses berubah. Periksa sesi sebelum mengirim.'},403)
    payload=json.dumps(plan,separators=(',',':'),allow_nan=False)
    if len(payload.encode())>131072:return None # choose Native before dispatch for unusually large legacy payloads
    params={'actor':actor.id,'role':actor.role,'digest':hashlib.sha256(payload.encode()).hexdigest()}
    # Release Native's read transaction; no reservation/lock crosses HTTP.
    await db.rollback()
    try:
        response=await rr._KLIEN.post('/api/v1/timbang-kedua/simpan',json={'payload':payload},headers=proof(params))
        data=response.json()
        if response.status_code==200 and isinstance(data,dict) and data.get('kunci')==key and data.get('tersimpan') is True:
            return answer(data)
        if response.status_code in (403,409,422) and isinstance(data,dict):return answer(data,response.status_code)
    except (httpx.HTTPError,ValueError,TypeError):
        pass
    # POST may have committed. Never call Native, rotate the key, or assert failure.
    if not queued:
        from app.timbangan.web import render
        response=render(request,'kiriman_belum_dikonfirmasi.html',fields=list(form.multi_items()),ident=ident)
        response.status_code=503
        response.headers['Cache-Control']='no-store'
        response.headers['X-TeraFlow-Second-Writer']='laravel-rust'
        if plain:response.headers['X-TeraFlow-Plain-Incoming-Writer']='laravel-rust'
        if plain_external:response.headers['X-TeraFlow-Plain-External-Incoming-Writer']='laravel-rust'
        if plain_bebas:response.headers['X-TeraFlow-Plain-Bebas-Writer']='laravel-rust'
        if plain_mandiri:response.headers['X-TeraFlow-Plain-Mandiri-Writer']='laravel-rust'
        if plain_return:response.headers['X-TeraFlow-Plain-Return-Writer']='laravel-rust'
        return response
    return answer({'kunci':key,'tersimpan':False,'pesan':'Server belum mengonfirmasi penyimpanan. Periksa status/kirim ulang dengan kunci yang sama; jangan membuat kiriman pengganti.'},503)
