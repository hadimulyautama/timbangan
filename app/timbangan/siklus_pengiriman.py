"""Paired consumer v2: PadiFlow owns normative reference; Native owns measured mass.

No fuzzy backfill. Outbox and correction commit together; all HTTP occurs
before row locks or after commit. Feature stays off until paired operator, image and rollback gates pass.
"""
import base64,dataclasses,hashlib,hmac,json,os,time
from uuid import UUID
from datetime import datetime,timezone
from sqlalchemy import select
from app.config import settings
from app.timbangan import service,pengiriman,klien_produksi
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganSiklusPengiriman as Binding,TimbanganKoreksiSiklus as Receipt
from hmu_identitas.model import Akun
from hmu_core import User
from hmu_identitas.ruang_data import RuangData

class Konflik(service.LayananError):pass

def aktif():return os.getenv('TERAFLOW_SIKLUS_PENGIRIMAN_V2','0')=='1'
def uuid(v):
    try:
        if str(UUID(v))!=v:raise ValueError()
    except (ValueError,TypeError,AttributeError):raise Konflik('Identitas/kunci siklus tidak sah.') from None
    return v

def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
def company():return RuangData.lingkungan(wajib=True).company_id

def identity(e):
    if not isinstance(e,dict) or e.get('contract')!=2 or e.get('company_id')!=company():raise Konflik('Perusahaan atau kontrak sumber berubah.')
    uuid(e.get('siklus_id'))
    if 'tiket_id' not in e or(e['tiket_id'] is not None and(type(e['tiket_id'])is not int or e['tiket_id']<=0)):raise Konflik('Status binding sumber belum sah.')
    for k in ('perintah_id',):
        if type(e.get(k))is not int or e[k]<=0:raise Konflik('Identitas pemilik/perintah belum sah.')
    if e.get('kiriman_id')is not None and(type(e['kiriman_id'])is not int or e['kiriman_id']<=0):raise Konflik('Identitas pengiriman belum sah.')
    if e.get('pelanggan_id')is not None and(type(e['pelanggan_id'])is not int or e['pelanggan_id']<=0):raise Konflik('Pemilik sumber belum sah.')
    if e.get('kode_perintah')is not None and(not isinstance(e['kode_perintah'],str)or not e['kode_perintah']or len(e['kode_perintah'])>100):raise Konflik('Perintah sumber belum sah.')
    if type(e.get('versi_sumber'))is not int or e['versi_sumber']<0:raise Konflik('Versi sumber wajib sah.')
    value={k:e[k]for k in('company_id','siklus_id','perintah_id','kode_perintah','kiriman_id','pelanggan_id')}
    rec=e.get('penerima_ids')
    if rec is None and e.get('sumber'):rec=sorted([[r['perintah_id'],r['pelanggan_id']]for r in e['sumber']['penerima']])
    if rec is not None and(not isinstance(rec,list)or not rec or any(not isinstance(r,list)or len(r)!=2 or any(type(v)is not int or v<=0 for v in r)for r in rec)or len({tuple(r)for r in rec})!=len(rec)):raise Konflik('Identitas penerima sumber tidak sah.')
    value['penerima_ids']=rec
    return value

def envelope(e):
    """Never put prices or arbitrary peer fields into a browser proof/audit."""
    ident=identity(e)
    if e.get('status')not in ('memuat','dimuat'):raise Konflik('Status muat sumber belum sah.')
    try:src=pengiriman.cuplikan(e.get('sumber'))if e['status']=='dimuat'else None
    except pengiriman.MuatanTidakSah as exc:raise Konflik(str(exc))from exc
    if src and len(src['muatan'])>32:raise Konflik('Muatan di luar irisan kontrak.')
    result=dict(contract=2,**ident,tiket_id=e['tiket_id'],status=e['status'],versi_sumber=e['versi_sumber'],sidik_sumber=e.get('sidik_sumber'),sumber=src)
    if len(json.dumps(result))>65536:raise Konflik('Respons sumber terlalu besar.')
    return result

async def actor(db,a,*,shared=False):
    expected=a.token_version
    fresh=await db.get(TimbanganAkun,a.id,populate_existing=True)
    if fresh is None or fresh.status!='aktif' or fresh.token_version!=expected:raise Konflik('Sesi operator berubah.')
    account=await db.get(Akun,fresh.akun_id,populate_existing=True)if fresh.akun_id else None
    user=await db.get(User,account.user_id,populate_existing=True)if account else None
    if fresh.akun_id and(not account or account.status!='aktif' or not user or user.status!='aktif'):raise Konflik('Aktor bersama tidak aktif.')
    if shared and not account:raise Konflik('Verifikasi tertunda: tautkan akun operator PadiFlow terlebih dahulu.')
    return dict(akun_id=fresh.id,token_version=fresh.token_version,actor_id=account.id if account else None,actor_version=account.token_version if account else None)

def seal(data):
    from app.timbangan.security import _kunci
    raw=base64.urlsafe_b64encode(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).decode().rstrip('=')
    return raw+'.'+hmac.new(_kunci(),b'tf-cycle-consumer-v2\0'+raw.encode(),hashlib.sha256).hexdigest()

def open_seal(token,*,expired=False):
    from app.timbangan.security import _kunci
    try:
        if not isinstance(token,str)or len(token)>131072:raise ValueError()
        raw,sig=token.split('.')
        if not hmac.compare_digest(sig,hmac.new(_kunci(),b'tf-cycle-consumer-v2\0'+raw.encode(),hashlib.sha256).hexdigest()):raise ValueError()
        d=json.loads(base64.urlsafe_b64decode(raw+'='*(-len(raw)%4)))
        if not expired and not time.time()<d['exp']<=time.time()+901:raise ValueError()
        identity(d['envelope']);return d
    except (ValueError,TypeError,KeyError):raise Konflik('Pratinjau sumber kedaluwarsa atau tidak sah; baca ulang.')from None

async def read_cycle(cycle,who):
    from .siklus_padiflow import read
    return await read(uuid(cycle),who,actual=False)

async def read_source(cycle,who):
    from .siklus_padiflow import read
    return await read(uuid(cycle),who,actual=True)

async def prepare_ack(body,who):
    from .siklus_padiflow import prepare
    return await prepare(body,who)

async def send_ack(body,who):
    from .siklus_padiflow import ack
    return await ack(body,who)

async def binding(db,tid):
    room=RuangData.lingkungan(wajib=aktif())
    if room is None:return None
    return await db.scalar(select(Binding).where(Binding.company_id==room.company_id,Binding.transaksi_id==tid))

def source(e,b):
    current=identity(e);old=b.identitas_sumber
    if any(current[k]!=v for k,v in old.items()if v is not None)or e.get('status')!='dimuat' or not current['penerima_ids']:raise Konflik('Siklus/pemilik berubah atau muat belum dikonfirmasi.')
    s=pengiriman.cuplikan(e.get('sumber'))
    if e['tiket_id']!=b.transaksi_id:raise Konflik('Binding PadiFlow tertunda: Admin PadiFlow perlu menautkan tiket yang sama melalui sesi dan izin existing.')
    if not isinstance(e.get('sidik_sumber'),str)or len(e['sidik_sumber'])!=64 or any(c not in '0123456789abcdef'for c in e['sidik_sumber']):raise Konflik('Sidik acuan sumber belum sah.')
    if len(s['muatan'])>32 or s['sidik_sumber']!=e.get('sidik_sumber'):raise Konflik('Sidik acuan normatif muatan berbeda.')
    if s['kiriman_id']!=e['kiriman_id'] or s['kode_perintah']!=e['kode_perintah']:raise Konflik('Perjalanan sumber berbeda.')
    if any([r['perintah_id'],r['pelanggan_id']]not in current['penerima_ids']for r in s['muatan']):raise Konflik('Pemilik/perintah muatan berbeda.')
    return s

async def first_proof(db,a,cycle):
    if not aktif():raise Konflik('Kontrak siklus belum diaktifkan.')
    who=await actor(db,a,shared=True);await db.commit()
    e=envelope(await read_cycle(uuid(cycle),who))
    if e['siklus_id']!=cycle or e.get('status')not in ('memuat','dimuat'):raise Konflik('Siklus sumber tidak aktif.')
    if e['tiket_id'] is not None:raise Konflik('Siklus sudah mempunyai tiket kanonis; buka tiket tersebut, jangan membuat pengganti.')
    return seal(dict(mode='first',actor=who,envelope=e,exp=int(time.time())+600))

async def first(db,*,akun,data,ip,komit):
    if not aktif():raise Konflik('Siklus pengiriman belum aktif; jangan membuat tiket pengganti.')
    if data.arah!='KELUAR'or data.jenis_kode!='PENGIRIMAN'or data.jasa or data.pengiriman_pk_id or data.cara_timbang!='DUA_KALI':raise Konflik('Siklus hanya untuk pengiriman reguler.')
    who=await actor(db,akun,shared=True);cycle=uuid(data.siklus_pengiriman_id)
    # MAC/actor remain mandatory even for a replay whose preview time expired.
    proof=open_seal(data.segel_siklus,expired=True);ident=identity(proof['envelope'])
    if proof['mode']!='first'or proof['actor']!=who or ident['siklus_id']!=cycle:raise Konflik('Siklus/aktor formulir berbeda.')
    if data.supplier_id not in (None,ident['pelanggan_id']):raise Konflik('Pemilik tiket harus sama dengan pemilik siklus sumber.')
    # KELUAR Native form intentionally has no party selector: derive owner
    # from the authenticated source, never from a browser/actor ID.
    data.supplier_id=ident['pelanggan_id']
    existing=await db.get(Binding,(company(),cycle))
    if not existing or not existing.transaksi_id:
        latest=envelope(await read_cycle(cycle,who))
        if latest.get('tiket_id')is not None:raise Konflik('Sumber sudah terikat ke tiket; jangan membuat binding baru.')
        if identity(latest)!=ident or latest['versi_sumber']!=proof['envelope']['versi_sumber']:
            raise Konflik('Sumber berubah sejak formulir dibuka; baca ulang siklus yang sama.')
    values=dataclasses.asdict(data)
    for k in ('kunci','segel_siklus','dibuat_offline'):values.pop(k,None)
    signature=digest(dict(actor=who,values=values))
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sq_insert
    insert=pg_insert if db.bind.dialect.name=='postgresql' else sq_insert
    # PK waits for the first writer; claim, Native ticket and transport receipt
    # stay in the same transaction. A failed Native write removes the claim.
    await db.execute(insert(Binding).values(company_id=company(),siklus_id=cycle,sidik_awal=signature,identitas_sumber=ident,akun_id=akun.id).on_conflict_do_nothing(index_elements=['company_id','siklus_id']))
    b=await db.scalar(select(Binding).where(Binding.company_id==company(),Binding.siklus_id==cycle).with_for_update().execution_options(populate_existing=True))
    if b.sidik_awal!=signature or any(b.identitas_sumber.get(k)!=v for k,v in ident.items()if v is not None):raise Konflik('Siklus sudah dipakai dengan isi/aktor berbeda; buka tiket kanonis.')
    if b.transaksi_id:
        t=(await service.ambil_transaksi(db,b.transaksi_id)).trx
    else:
        open_seal(data.segel_siklus)
        if await service.ambil_kunci(db,cycle):raise Konflik('Kunci siklus sudah ada tanpa binding terbukti; jangan mengambil alih riwayat.')
        t=await service._simpan_timbang_pertama_native(db,akun=akun,data=dataclasses.replace(data,kunci=cycle),ip=ip,komit=False)
        b.transaksi_id=t.id;await db.flush()
    if komit:await db.commit()
    return t

async def second_preview(db,*,akun,trx,berat_kg):
    if not aktif():raise Konflik('Kontrak siklus belum aktif.')
    b=await binding(db,trx.id)
    if not b:raise Konflik('Binding siklus tidak ditemukan.')
    who=await actor(db,akun,shared=True);await db.commit()
    e=envelope(await read_source(b.siklus_id,who));s=source(e,b)
    proof=seal(dict(mode='second',actor=who,envelope=e,tiket_id=trx.id,versi_tiket=service.versi_tiket(trx),berat_kg=berat_kg,exp=int(time.time())+600))
    return s,proof

async def binding_status(db,akun,t):
    b=await binding(db,t.id)
    if not b:return None
    who=await actor(db,akun);await db.commit()
    return await binding_status_read(b.siklus_id,t.id,who)

async def binding_status_read(cid,tid,who):
    if not who['actor_id']:return 'Binding PadiFlow belum dapat diperiksa: akun PadiFlow belum tertaut.'
    try:
        e=envelope(await read_cycle(cid,who))
        if e.get('tiket_id')==tid:return 'Binding tiket PadiFlow terkonfirmasi. ACK acuan tetap langkah sinkronisasi tersendiri.'
        if e.get('tiket_id') is None:return 'Binding PadiFlow tertunda. Admin PadiFlow perlu menautkan tiket ini melalui sesi dan izin existing; operator TeraFlow tidak berwenang menautkan.'
        return 'Binding PadiFlow berbeda. Hentikan penyelesaian dan periksa tiket kanonis bersama Admin PadiFlow.'
    except (klien_produksi.ProduksiTakTersedia,Konflik):
        return 'Binding PadiFlow belum dapat diperiksa. Sambungan atau sesi perlu dipulihkan; tiket lokal tetap sama.'

async def preview(db,*,akun,trx,versi):
    if not aktif():raise Konflik('Kontrak siklus belum aktif.')
    if not trx.selesai:raise Konflik('Koreksi acuan memerlukan tiket selesai yang sama.')
    if not versi:raise Konflik('Versi tiket wajib diisi.')
    service.pastikan_versi(trx,versi)
    b=await binding(db,trx.id)
    if not b:raise Konflik('Tiket lama tidak diberi binding baru lewat koreksi.')
    who=await actor(db,akun,shared=True);ident=dict(b.identitas_sumber);await db.commit()
    e=envelope(await read_source(ident['siklus_id'],who));s=source(e,b)
    check_tare(trx,s)
    proof=seal(dict(mode='correction',actor=who,envelope=e,tiket_id=trx.id,versi_tiket=versi,exp=int(time.time())+600))
    return s,proof

def reference_rows(t,s):
    """Source item IDs map reference kg, never overwrite physical packaging.

    Added/removed items carry zero new physical tare. Existing physical rows
    remain even at zero reference. No proportional allocation or fuzzy match.
    """
    old=(t.pengiriman_snapshot or {}).get('muatan',[])
    if len(old)!=len(t.muatan):raise Konflik('Asal muatan fisik tidak dapat dipastikan; periksa tiket.')
    ids=[r.get('outgoing_item_id')for r in old]
    if any(type(i)is not int or i<=0 for i in ids)or len(set(ids))!=len(ids):raise Konflik('Identitas item fisik historis belum sah.')
    incoming={r['outgoing_item_id']:r for r in s['muatan']}
    if len(incoming)!=len(s['muatan'])or any(type(i)is not int or i<=0 for i in incoming):raise Konflik('Item acuan tidak unik.')
    result=[]
    for item,m in zip(ids,t.muatan):
        r=incoming.pop(item,None)
        if r and r['jenis_kode']!=m.jenis_kode:raise Konflik('Jenis item berubah; koreksi fisik perlu bukti tersendiri.')
        result.append(service.InputMuatan(jenis_kode=m.jenis_kode,jumlah_karung=m.jumlah_karung,tara_per_karung_kg=float(m.tara_per_karung_kg),tara_standar_id=m.tara_standar_id,berat_acuan_kg=float(r['berat_kg'])if r else 0,nomor_acuan=m.nomor_acuan,catatan=m.catatan))
    for r in incoming.values():
        result.append(service.InputMuatan(jenis_kode=r['jenis_kode'],jumlah_karung=0,tara_per_karung_kg=0,berat_acuan_kg=float(r['berat_kg']),nomor_acuan=r['kode_perintah'],catatan=r['nama']))
    return result

def check_tare(t,s):reference_rows(t,s)

async def correct(db,*,akun,trx,versi,kunci,proof,alasan):
    if not aktif():raise Konflik('Kontrak siklus belum aktif.')
    uuid(kunci)
    if not versi or not(alasan or '').strip():raise Konflik('Versi tiket dan alasan koreksi wajib diisi.')
    who=await actor(db,akun)
    signature=digest(dict(tiket_id=trx.id,versi=versi,proof=proof,alasan=alasan,akun_id=akun.id))
    old=await db.get(Receipt,kunci)
    if old:
        if old.company_id!=company()or old.akun_id!=akun.id or old.sidik!=signature:raise Konflik('Kunci koreksi sudah dipakai untuk isi/aktor berbeda.')
        await db.commit();return await deliver(db,akun=akun,kunci=kunci)
    service.pastikan_versi(trx,versi)
    p=open_seal(proof);b=await binding(db,trx.id)
    if not b or p.get('mode')!='correction'or p.get('tiket_id')!=trx.id or p.get('versi_tiket')!=versi or p.get('actor')!=who:raise Konflik('Pratinjau bukan untuk tiket/aktor/versi ini.')
    desired=source(p['envelope'],b);check_tare(trx,desired)
    if not who['actor_id']:raise Konflik('Verifikasi tertunda: aktor bersama belum tertaut; baca ulang dengan akun tertaut.')
    await db.commit()
    latest=envelope(await read_source(b.siklus_id,who))
    if digest(latest)!=digest(p['envelope']):raise Konflik('Sumber berubah sejak pratinjau; konfirmasi ulang sebelum Simpan.')
    # Serialise concurrent different keys on the same ticket; recheck version.
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sq_insert
    insert=pg_insert if db.bind.dialect.name=='postgresql' else sq_insert
    await db.execute(insert(Receipt).values(created_at=datetime.now(timezone.utc),kunci=kunci,company_id=company(),siklus_id=b.siklus_id,transaksi_id=trx.id,akun_id=akun.id,sidik=signature,status='preparing',permintaan={},jawaban={}).on_conflict_do_nothing(index_elements=['kunci']))
    receipt=await db.get(Receipt,kunci,populate_existing=True)
    if receipt.sidik!=signature or receipt.akun_id!=akun.id:raise Konflik('Kunci koreksi konflik.')
    if receipt.status=='preparing':
        await db.refresh(trx,with_for_update=True);service.pastikan_versi(trx,versi)
        before=tuple(round(float(v or 0),6)for v in(trx.timbang1_kg,trx.timbang2_kg,trx.total_tara_kg,trx.tara_lain_kg,trx.berat_barang_kg))
        await service._koreksi_transaksi_native(db,akun=akun,trx=trx,perubahan={},versi=versi,alasan=alasan,pengiriman_snapshot=desired,komit=False,acuan_saja=True)
        await db.flush();await db.refresh(trx)
        if before!=tuple(round(float(v or 0),6)for v in(trx.timbang1_kg,trx.timbang2_kg,trx.total_tara_kg,trx.tara_lain_kg,trx.berat_barang_kg)):raise Konflik('Koreksi acuan mengubah hasil fisik; perubahan dibatalkan.')
        receipt.permintaan=dict(contract=2,company_id=company(),siklus_id=b.siklus_id,tiket_id=trx.id,kunci=kunci,versi_tiket=service.versi_tiket(trx),versi_sumber=latest['versi_sumber'],sidik_sumber=latest['sidik_sumber'])
        receipt.status='pending';receipt.jawaban=dict(tersimpan=True,selesai=False,status='pending',tiket_id=trx.id,kunci=kunci,pesan='Koreksi lokal tersimpan; verifikasi PadiFlow tertunda.',jenis='correction',aktor_lokal=who)
    # Includes no-op Native correction: release row lock before ANY callback.
    await db.commit();return await deliver(db,akun=akun,kunci=kunci)

async def deliver(db,*,akun,kunci):
    r=await db.get(Receipt,uuid(kunci),populate_existing=True)
    if not r or r.company_id!=company():raise Konflik('Receipt koreksi tidak ditemukan.')
    t=(await service.ambil_transaksi(db,r.transaksi_id)).trx
    allowed,why=service.boleh_mengubah(t,akun)
    if not allowed:raise Konflik(why)
    who=await actor(db,akun);body=dict(r.permintaan);result=dict(r.jawaban)
    if service.versi_tiket(t)!=body['versi_tiket']:raise Konflik('Tiket berubah setelah koreksi; buka pratinjau terbaru.')
    await db.commit()
    label='Timbang' if result.get('jenis')=='second' else 'Koreksi'
    if not who['actor_id']:
        result={**result,'selesai':False,'status':'pending','pesan':label+' lokal tersimpan; verifikasi tertunda karena akun PadiFlow belum tertaut.'}
        r=await db.get(Receipt,kunci,populate_existing=True);r.status='pending';r.jawaban=result;await db.commit();return result
    result={**result,'selesai':False,'status':'pending','pesan':label+' lokal tersimpan; verifikasi PadiFlow tertunda.'}
    try:
        if not body.get('versi_tiket_peer'):
            body['versi_tiket_peer']=await prepare_ack(body,who)
            r=await db.get(Receipt,kunci,populate_existing=True);r.permintaan=body;await db.commit()
        ack=await send_ack(body,who)
    except (klien_produksi.ProduksiTakTersedia,Konflik):
        r=await db.get(Receipt,kunci,populate_existing=True);r.status='pending';r.jawaban=result;await db.commit();return result
    keys=('contract','company_id','siklus_id','tiket_id','kunci','versi_tiket','versi_sumber','sidik_sumber')
    if not isinstance(ack,dict)or ack.get('selesai')is not True or any(ack.get(k)!=body[k]for k in keys):
        r=await db.get(Receipt,kunci,populate_existing=True);r.status='pending';r.jawaban=result;await db.commit();return result
    r=await db.get(Receipt,kunci,populate_existing=True)
    r.status='confirmed';r.jawaban={**result,'selesai':True,'status':'confirmed','pesan':label+' dan verifikasi PadiFlow terkonfirmasi.','aktor_verifikasi':who};await db.commit()
    return dict(r.jawaban)

async def finish(db,*,akun,trx,kunci,berat_kg,waktu_operator,catatan,proof=None):
    if not aktif():raise Konflik('Kontrak siklus belum aktif.')
    uuid(kunci);who=await actor(db,akun)
    b=await binding(db,trx.id)
    if not b:raise Konflik('Binding siklus tidak ditemukan.')
    signature=digest(dict(mode='second',tiket=trx.id,kunci=kunci,berat=berat_kg,waktu=waktu_operator,catatan=catatan,akun=akun.id,proof=proof))
    r=await db.get(Receipt,kunci)
    if r:
        if r.sidik!=signature or r.akun_id!=akun.id or r.company_id!=company():raise Konflik('Kunci timbang kedua konflik.')
        await db.commit();return await deliver(db,akun=akun,kunci=kunci)
    if not who['actor_id']:raise Konflik('Aktor PadiFlow belum tertaut; simpan sementara, verifikasi tertunda.')
    p=open_seal(proof)
    if p.get('mode')!='second'or p.get('actor')!=who or p.get('tiket_id')!=trx.id or p.get('versi_tiket')!=service.versi_tiket(trx)or p.get('berat_kg')!=berat_kg:raise Konflik('Pratinjau timbang kedua berubah; baca ulang sebelum Simpan.')
    # Transport may already hold its receipt reservation, never a ticket lock.
    e=envelope(await read_source(b.siklus_id,who));s=source(e,b)
    if digest(e)!=digest(p['envelope']):raise Konflik('Acuan normatif berubah sejak pratinjau; baca dan konfirmasi ulang sebelum Simpan.')
    b.identitas_sumber=identity(e)
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sq_insert
    insert=pg_insert if db.bind.dialect.name=='postgresql'else sq_insert
    await db.execute(insert(Receipt).values(created_at=datetime.now(timezone.utc),kunci=kunci,company_id=company(),siklus_id=b.siklus_id,transaksi_id=trx.id,akun_id=akun.id,sidik=signature,status='preparing',permintaan={},jawaban={}).on_conflict_do_nothing(index_elements=['kunci']))
    r=await db.get(Receipt,kunci,populate_existing=True)
    if r.sidik!=signature or r.akun_id!=akun.id:raise Konflik('Kunci timbang kedua konflik.')
    if r.status=='preparing':
        t=await service._simpan_timbang_kedua_native(db,akun=akun,kode=trx.kode,berat_kg=berat_kg,waktu_operator=waktu_operator,catatan=catatan,pengiriman_snapshot=s,komit=False)
        await db.flush();await db.refresh(t)
        r.permintaan=dict(contract=2,company_id=company(),siklus_id=b.siklus_id,tiket_id=t.id,kunci=kunci,versi_tiket=service.versi_tiket(t),versi_sumber=e['versi_sumber'],sidik_sumber=e['sidik_sumber'])
        r.status='pending';r.jawaban=dict(tersimpan=True,selesai=False,status='pending',tiket_id=t.id,kunci=kunci,pesan='Timbang lokal tersimpan; verifikasi PadiFlow tertunda.',jenis='second',aktor_lokal=who)
    await db.commit();return await deliver(db,akun=akun,kunci=kunci)


async def state(db,t):
    return await db.scalar(select(Receipt).where(Receipt.company_id==company(),Receipt.transaksi_id==t.id,Receipt.permintaan['versi_tiket'].as_string()==service.versi_tiket(t)).order_by(Receipt.created_at.desc(),Receipt.kunci.desc()).limit(1))
