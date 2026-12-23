"""Pengaitan tiket mandiri ke kontrak by-ticket lama yang sudah berwenang.

Bukan binding v2 atau protokol baru. Satu bacaan pertama lokal diberi asal
server saat audit pertamanya ditulis. Sesudah Admin PadiFlow memilih tiket
itu, pembaca API existing hanya boleh menyiapkan penyelesaian tiket yang
sama. Bukti bertipe ini tidak diterima dari form/JSON browser dan tidak
menjadi hak layanan baru. Tiket historis tidak diberi asal secara retroaktif.
"""
from dataclasses import dataclass
import json
import time
from sqlalchemy import select
from hmu_identitas.ruang_data import RuangData
from app.timbangan import service, pengiriman, siklus_pengiriman as cycle
from app.timbangan.models import TimbanganAudit

KONTRAK='pengiriman-mandiri-by-ticket-v1'
PESAN='Tiket legacy belum mempunyai identitas siklus terbukti; jangan membuat pengganti atau menebak tautannya.'


def asal(data, akun):
    return dict(contract=KONTRAK, **RuangData.lingkungan(wajib=True).klaim(),
                kunci=cycle.uuid(data.kunci), akun_id=akun.id)


async def asal_terbukti(db, t):
    if (t.arah!='KELUAR' or t.jenis_kode!='PENGIRIMAN' or t.cara_timbang!='DUA_KALI'
            or t.jasa or t.pengiriman_pk_id or not t.kunci_kiriman):
        return False
    try: cycle.uuid(t.kunci_kiriman)
    except cycle.Konflik: return False
    row=await db.scalar(select(TimbanganAudit).where(
        TimbanganAudit.aksi=='SIMPAN_TIMBANG_1', TimbanganAudit.entitas=='transaksi',
        TimbanganAudit.entitas_id==t.kode).order_by(TimbanganAudit.id).limit(1))
    try: stamp=json.loads(row.nilai_sesudah).get('pengiriman_mandiri') if row else None
    except (TypeError,ValueError,AttributeError): return False
    expected=dict(contract=KONTRAK, **RuangData.lingkungan(wajib=True).klaim(),
                  kunci=t.kunci_kiriman, akun_id=t.timbang1_petugas_id)
    return stamp==expected and row.akun_id==t.timbang1_petugas_id


def sumber_sah(data):
    try:s=pengiriman.cuplikan(data)
    except pengiriman.MuatanTidakSah as exc:raise service.LayananError(str(exc)) from exc
    # Jangan menurunkan sumber v2 menjadi tautan legacy. Sumber ini hanya
    # berasal dari GET /pengiriman/tiket/{id}/muatan yang sudah live.
    sidik=s.get('sidik_sumber')
    if ('siklus_id' in s or 'versi_sumber' in s or not isinstance(sidik,str)
            or len(sidik)!=64 or any(c not in '0123456789abcdef' for c in sidik)):
        raise service.LayananError('Identitas/sidik tautan muatan PadiFlow belum sah.')
    recipients=s['penerima']
    if not recipients or (not s['kiriman_id'] and len(recipients)!=1):
        raise service.LayananError('Seluruh penerima tautan muatan wajib tersedia.')
    owners={}
    for r in recipients:
        if (any(type(r.get(k))is not int or r[k]<=0 for k in ('perintah_id','pelanggan_id'))
                or not isinstance(r.get('kode_perintah'),str) or not r['kode_perintah']
                or r['perintah_id'] in owners):
            raise service.LayananError('Pemilik/perintah tautan muatan tidak sah.')
        owners[r['perintah_id']]=r
    seen=set();used=set()
    for r in s['muatan']:
        item=r.get('outgoing_item_id');owner=owners.get(r.get('perintah_id'))
        if (type(item)is not int or item<=0 or item in seen or not owner
                or any(r.get(k)!=owner[k] for k in ('kode_perintah','pelanggan_id','pelanggan'))):
            raise service.LayananError('Item dan pemilik tautan muatan tidak sesuai.')
        seen.add(item);used.add(r['perintah_id'])
    if used!=set(owners):raise service.LayananError('Rincian seluruh penerima belum lengkap.')
    return s


@dataclass(frozen=True)
class BuktiTautan:
    company_id:int
    ruang_id:str
    tiket_id:int
    kunci:str
    versi_tiket:str
    aktor:tuple
    sidik:str
    dibuat:float


async def baca(db, akun, t):
    if not await asal_terbukti(db,t):raise service.LayananError(PESAN)
    if await cycle.binding(db,t.id):raise service.LayananError('Tiket ini memakai kontrak siklus tertaut.')
    room=RuangData.lingkungan(wajib=True)
    who=await cycle.actor(db,akun)
    version=service.versi_tiket(t)
    # Tepat SATU pembacaan peer existing, berdasarkan ID tiket kanonis.
    # PadiFlow memeriksa tautan eksplisit, status muat, pasangan dan scope.
    # Tidak ada lock tiket lokal selama HTTP; bukan pencarian dari plat/nama.
    try:data=sumber_sah(await pengiriman.baca(db,t.id))
    except pengiriman.MuatanTidakSah as exc:raise service.LayananError(str(exc)) from exc
    return data,BuktiTautan(room.company_id,room.ruang_id,t.id,t.kunci_kiriman,
        version,tuple(sorted(who.items())),cycle.digest(data),time.monotonic())


async def pastikan(db, akun, t, data, proof):
    if not isinstance(proof,BuktiTautan):raise service.LayananError(PESAN)
    room=RuangData.lingkungan(wajib=True)
    # HTTP sudah selesai. Kunci dan baca ulang sebelum writer Native agar
    # perubahan aktor/tiket selama pembacaan peer tidak ikut tersimpan.
    await db.refresh(t,with_for_update=True)
    who=await cycle.actor(db,akun)
    if (proof.company_id!=room.company_id or proof.ruang_id!=room.ruang_id
            or proof.tiket_id!=t.id or proof.kunci!=t.kunci_kiriman
            or proof.aktor!=tuple(sorted(who.items()))
            or not 0<=time.monotonic()-proof.dibuat<=90
            or proof.versi_tiket!=service.versi_tiket(t)
            or proof.sidik!=cycle.digest(sumber_sah(data))
            or not await asal_terbukti(db,t) or await cycle.binding(db,t.id)):
        raise service.LayananError('Pengaitan muatan berubah; baca ulang tiket yang sama sebelum menyelesaikan.')
