"""Source-pinned Rust aggregate; canonical report/list remain the fallback.

Each list/count is a single read-only snapshot. Summary and list are independent
sections, as on the old READ COMMITTED report; no cross-request snapshot claim.
"""
from __future__ import annotations
import asyncio,base64,hashlib,hmac,json,os,time
from dataclasses import asdict
from datetime import date
from decimal import Decimal,InvalidOperation
from functools import lru_cache
from pathlib import Path
import httpx
from sqlalchemy import select,func,text
from app.timbangan import service,logic,riwayat_rust
from app.timbangan.db import sesi_db
from app.timbangan.models import TimbanganPemeriksaan,TimbanganTransaksi

COUNTS=('jumlah','tiket_terbuka','perlu_periksa','pemeriksaan_terbuka','jumlah_pemeriksaan_terbuka')
WEIGHTS=('masuk_kg','keluar_kg','total_barang_kg','total_selisih_kg')
SOURCE={'service.py':'b5e383a3ab1ea246b3ada1b715c1f0487c365646a2ead57e481fd23401716b18','models.py':'34bbf8b58ddc7ddf595798c666b9bf5925cc8c3a94b66ce58e0060057665713e','logic.py':'5295362897fa1de0a9c772ad3247e45e82d904c7dc3ae00e9510edd781a37aca'}
@lru_cache(maxsize=1)
def sumber_cocok():
    root=Path(__file__).resolve().parents[2]
    try:return all(hashlib.sha256((root/p).read_bytes()).hexdigest()==v for p,v in SOURCE.items())
    except OSError:return False

def angka(x):
    d=Decimal(str(x))
    if not d.is_finite():raise ValueError('Bobot tidak sah')
    return format(d.quantize(Decimal('0.001')),'f')

def codec(raw):
    if not isinstance(raw,dict) or set(raw)!=set(COUNTS+WEIGHTS):raise ValueError('Kontrak berbeda')
    if any(type(raw[k]) is not int or raw[k]<0 for k in COUNTS):raise ValueError('Jumlah tidak sah')
    if raw['tiket_terbuka']>raw['jumlah'] or raw['perlu_periksa']>raw['jumlah']:raise ValueError('Jumlah tidak cocok')
    if any(not isinstance(raw[k],str) for k in WEIGHTS):raise ValueError('Bobot harus desimal')
    data={**raw,**{k:angka(raw[k]) for k in WEIGHTS}}
    if Decimal(data['total_barang_kg'])!=Decimal(data['masuk_kg'])+Decimal(data['keluar_kg']):raise ValueError('Total berbeda')
    # Existing RingkasanDashboard converts aggregate NUMERIC to floats before
    # presentation. Do not silently change its displayed result at magnitudes
    # where that conversion loses a milligram: use the canonical fallback.
    if any(angka(float(raw[k]))!=data[k] for k in WEIGHTS):raise ValueError('Presisi pembaca lama berbeda')
    if angka(float(raw['masuk_kg'])+float(raw['keluar_kg']))!=data['total_barang_kg']:raise ValueError('Penjumlahan pembaca lama berbeda')
    return data

async def rust(actor,f):
    rr=riwayat_rust
    if (not sumber_cocok() or os.environ.get('TERAFLOW_RUST_REKAP','1')!='1'
        or f.dari in (date.min,date.max) or f.sampai in (date.min,date.max)
        or not rr._aktif() or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None):return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    proof={**claims,'actor':actor.id,'role':actor.role,'exp':int(time.time())+2,'path':'/timbangan/api/v1/rekap','contract':1,
           'params':{'dari':f.dari.isoformat(),'sampai':f.sampai.isoformat(),'status':sorted(logic.STATUS_WAJIB_PERIKSA)}}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        async with asyncio.timeout(2.5):
            r=await rr._KLIEN.get('/api/v1/rekap',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':sig})
            if r.status_code!=200 or len(r.content)>32*1024:return None
            return codec(r.json())
    except (TimeoutError,httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,InvalidOperation):return None

async def readonly(db):
    if db.get_bind().dialect.name=='postgresql':
        await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
        await db.execute(text('SET TRANSACTION READ ONLY'))

async def native(f):
    async with sesi_db() as db:
        await readonly(db)
        result=asdict(await service.ringkasan_dashboard(db,service.FilterTransaksi(dari=f.dari,sampai=f.sampai),tanggal_literal=True))
        result['jumlah_pemeriksaan_terbuka']=await db.scalar(select(func.count(TimbanganPemeriksaan.id)).join(TimbanganTransaksi,TimbanganTransaksi.id==TimbanganPemeriksaan.transaksi_id).where(TimbanganPemeriksaan.status!=service.PEMERIKSAAN_SELESAI))
        for k in WEIGHTS:result[k]=angka(result[k])
        # Legacy floats may add a rounding tail. Quantized totals still match
        # canonical stored NUMERIC(…,3) at this display-only API boundary.
        return result

async def daftar(f):
    async with sesi_db() as db:
        await readonly(db)
        filt=service.FilterTransaksi(dari=f.dari,sampai=f.sampai,status_kontrol=sorted(logic.STATUS_WAJIB_PERIKSA))
        total=await service.hitung_transaksi(db,filt)
        page=min(f.halaman,max(1,(total+f.ukuran-1)//f.ukuran))
        rows=await service.daftar_transaksi(db,filt,batas=f.ukuran,offset=(page-1)*f.ukuran)
        ids=[b.trx.id for b in rows]
        sheets=(await db.scalars(select(TimbanganPemeriksaan).where(TimbanganPemeriksaan.transaksi_id.in_(ids)).order_by(TimbanganPemeriksaan.id))).all() if ids else []
        sheets={x.transaksi_id:x.status for x in sheets}
        names={x.kode:x.nama for x in await service.daftar_jenis(db,hanya_aktif=False)}
        return {'total':total,'halaman':page,'ukuran':f.ukuran,'baris':[
            {'id':b.trx.id,'kode':b.trx.kode,'pihak':b.pihak_tampil,'tanggal':b.trx.tanggal.isoformat(),
             'nomor_polisi':b.trx.nomor_polisi,'jenis':names.get(b.trx.jenis_kode,b.trx.jenis_kode),
             'status_kontrol':b.trx.status_kontrol,'status_label':logic.STATUS_LABEL.get(b.trx.status_kontrol,b.trx.status_kontrol or 'Belum tersedia'),
             'selisih_kg':angka(b.trx.selisih_kg) if b.trx.selisih_kg is not None else None,
             'pemeriksaan':sheets.get(b.trx.id)} for b in rows]}
