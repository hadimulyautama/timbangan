"""Snapshot satu tiket. Tidak ada UPDATE, perhitungan ulang atau sesi lintas request."""
from __future__ import annotations
import base64,hashlib,hmac,json,os,time
from decimal import Decimal,InvalidOperation
from datetime import datetime,date
from zoneinfo import ZoneInfo
from functools import lru_cache
from pathlib import Path
import httpx
from sqlalchemy import select,text,func
from app.config import settings
from app.timbangan import service,riwayat_rust
from app.timbangan.db import sesi_db,berzona
from app.timbangan.models import TimbanganTransaksi,TimbanganCetak,TimbanganPemeriksaan

# Data only: snapshots of stored results, never recompute official weights.
WEIGHTS=('timbang1_kg','timbang2_kg','berat_bermuatan_kg','berat_kosong_kg','tara_lain_kg','netto_timbangan_kg','total_tara_kg','berat_barang_kg','berat_acuan_kg','selisih_kg','selisih_persen','batas_bawah_kg','batas_atas_kg')
SCALARS=('id','kode','tanggal','arah','jenis_kode','cara_timbang','jasa','nomor_polisi','nama_sopir','jumlah_karung','status_kontrol','keterangan','status_tiket','status_transaksi','tutup_paksa_alasan','terkunci','jumlah_revisi','void_alasan','catatan','timbang1_waktu','timbang2_waktu','timbang2_waktu_sistem','created_at')
MUATAN=('urutan','jenis_kode','jumlah_karung','tara_per_karung_kg','berat_acuan_kg','nomor_acuan','catatan')
LANGKAH=('urutan','berat_kg','waktu','catatan')
CETAK=('urutan','format','ulang','revisi','alasan','waktu')
PEMERIKSAAN=('id','status','kategori_hasil','catatan_resolusi','ditutup_pada','dilaporkan_ke')
_SOURCE_HASHES={'service.py': 'b5e383a3ab1ea246b3ada1b715c1f0487c365646a2ead57e481fd23401716b18', 'models.py': '34bbf8b58ddc7ddf595798c666b9bf5925cc8c3a94b66ce58e0060057665713e', 'logic.py': '5295362897fa1de0a9c772ad3247e45e82d904c7dc3ae00e9510edd781a37aca', 'setelan.py': '700bad1b6356692dfef97f7b8e3a33e62c21fbaff3f89f98dbd44a99ec65008d'}  # Frozen after implementation; mismatch selects canonical fallback.

@lru_cache(maxsize=1)
def sumber_cocok():
    root=Path(__file__).resolve().parents[2]
    try:return bool(_SOURCE_HASHES) and all(hashlib.sha256((root/k).read_bytes()).hexdigest()==v for k,v in _SOURCE_HASHES.items())
    except OSError:return False

def stamp(v):
    if v is None:return None
    if isinstance(v,str):v=datetime.fromisoformat(v)
    return berzona(v).astimezone(ZoneInfo(settings.app_timezone)).isoformat()

def scalar(v):
    if isinstance(v,Decimal):return str(v)
    if isinstance(v,datetime):return stamp(v)
    if isinstance(v,date):return v.isoformat()
    return v

def cell(k,v):
    if v is not None and (k.endswith('_kg') or k=='selisih_persen'):
        scale=Decimal('0.0001') if k in ('tara_per_karung_kg','selisih_persen') else Decimal('0.001')
        return str(Decimal(str(v)).quantize(scale))
    return scalar(v)

def serialize(t,pihak,cetak):
    result={k:cell(k,getattr(t,k)) for k in SCALARS+WEIGHTS}
    result['pihak']=pihak
    for key,rows,cols in (('muatan',t.muatan,MUATAN),('langkah',t.penimbangan,LANGKAH),('cetak',cetak,CETAK)):
        result[key]=[{k:cell(k,getattr(r,k)) for k in cols} for r in rows]
    return result

async def native(ident,version=1):
    async with sesi_db() as db:
        if db.get_bind().dialect.name=='postgresql':
            await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
            await db.execute(text('SET TRANSACTION READ ONLY'))
        b=await service.ambil_transaksi(db,ident)
        if b is None:return {'state':'missing','ticket':None}
        t=b.trx
        # Integration detail readers own their data/permissions and remain intact.
        if not (t.partai or (version>=2 and t.arah=='BEBAS' and t.cara_timbang in ('DUA_KALI','SEKALI'))) or t.arah not in ('MASUK','BEBAS') or t.pengiriman_snapshot is not None or t.lintasan_transfer is not None or t.pengiriman_pk_id is not None:
            return {'state':'native','ticket':None}
        pemeriksaan=await service.pemeriksaan_transaksi(db,ident)
        if pemeriksaan is not None:
            if version!=3 or t.arah!='BEBAS' or t.status_tiket!='SELESAI' or pemeriksaan.status!='SELESAI':return {'state':'native','ticket':None}
            if await db.scalar(select(func.count()).select_from(TimbanganPemeriksaan).where(TimbanganPemeriksaan.transaksi_id==ident))!=1:return {'state':'native','ticket':None}
        cetak=list(await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id==ident).order_by(TimbanganCetak.urutan)))
        ticket=serialize(t,b.pihak_tampil,cetak)
        if version==3:ticket['pemeriksaan']={k:scalar(getattr(pemeriksaan,k)) for k in PEMERIKSAAN} if pemeriksaan is not None else None
        return {'state':'detail','ticket':ticket}

def codec(j,ident,version=1,*,transfer=False):
    if not isinstance(j,dict) or set(j)!= {'state','ticket'} or j['state'] not in ('missing','native','detail'):raise ValueError('Kontrak rincian berbeda')
    if j['state']!='detail':
        if j['ticket'] is not None:raise ValueError('Fallback membawa data')
        return j
    t=j['ticket']
    if not isinstance(t,dict) or set(t)!=set(SCALARS+WEIGHTS+('pihak','muatan','langkah','cetak')+(('pemeriksaan',) if version==3 else ())) or type(t['id']) is not int or t['id']!=ident or t['cara_timbang'] not in (('PARTAI','DUA_KALI','SEKALI') if version>=2 else ('PARTAI',)):raise ValueError('Tiket berbeda')
    if transfer:
        if t['arah']!='TRANSFER' or t['cara_timbang']!='DUA_KALI' or t['jasa'] or t.get('pemeriksaan') is not None:raise ValueError('Transfer di luar cakupan')
    elif t['cara_timbang']!='PARTAI' and t['arah']!='BEBAS':raise ValueError('Truk di luar cakupan')
    for k in ('jumlah_karung','jumlah_revisi'):
        if type(t[k]) is not int:raise ValueError('Jumlah berbeda')
    for k in ('jasa','terkunci'):
        if type(t[k]) is not bool:raise ValueError('Penanda berbeda')
    for k in set(SCALARS)-{'id','jumlah_karung','jumlah_revisi','jasa','terkunci'}:
        if t[k] is not None and not isinstance(t[k],str):raise ValueError('Teks berbeda')
    if not isinstance(t['pihak'],str):raise ValueError('Pihak berbeda')
    if t['status_tiket'] not in ('TERBUKA','SELESAI','DITUTUP_PAKSA') or t['status_transaksi'] not in ('AKTIF','VOID'):raise ValueError('Status tidak dikenal')
    for k in WEIGHTS:
        if t[k] is not None and (not isinstance(t[k],str) or not Decimal(t[k]).is_finite()):raise ValueError('Bobot berbeda')
    for k in ('timbang1_waktu','timbang2_waktu','timbang2_waktu_sistem','created_at'):t[k]=stamp(t[k])
    for key,cols in (('muatan',MUATAN),('langkah',LANGKAH),('cetak',CETAK)):
        if not isinstance(t[key],list):raise ValueError('Rincian berbeda')
        previous=0
        for row in t[key]:
            if not isinstance(row,dict) or set(row)!=set(cols) or type(row['urutan']) is not int or row['urutan']<previous:raise ValueError('Urutan berbeda')
            previous=row['urutan']
            for field in cols:
                if field.endswith('_kg') and (not isinstance(row[field],str) or not Decimal(row[field]).is_finite()):raise ValueError('Bobot rincian berbeda')
                if field in ('jumlah_karung','revisi') and type(row[field]) is not int:raise ValueError('Jumlah rincian berbeda')
                if field=='ulang' and type(row[field]) is not bool:raise ValueError('Penanda cetak berbeda')
                if field not in ('urutan','jumlah_karung','revisi','ulang') and not field.endswith('_kg') and row[field] is not None and not isinstance(row[field],str):raise ValueError('Teks rincian berbeda')
            if 'waktu' in row:row['waktu']=stamp(row['waktu'])
    if version==3 and t['pemeriksaan'] is not None:
        p=t['pemeriksaan']
        if not isinstance(p,dict) or set(p)!=set(PEMERIKSAAN) or type(p['id']) is not int or p['id']<=0 or p['status']!='SELESAI' or t['arah']!='BEBAS' or t['status_tiket']!='SELESAI':raise ValueError('Pemeriksaan di luar cakupan')
        if any(p[k] is not None and not isinstance(p[k],str) for k in PEMERIKSAAN if k!='id'):raise ValueError('Teks pemeriksaan berbeda')
        p['ditutup_pada']=stamp(p['ditutup_pada'])
    return j

async def rust(ident,actor,version=1):
    rr=riwayat_rust
    if version==3 and os.getenv('TERAFLOW_RUST_DETAIL_PEMERIKSAAN','1')!='1':return None
    if (version>=2 and os.getenv('TERAFLOW_RUST_DETAIL_TRUK','1')!='1'):return None
    if os.getenv('TERAFLOW_RUST_DETAIL','1')!='1' or not sumber_cocok() or not rr._aktif() or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None:return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    # The same private proof gate checks signed identity/role, tenant, expiry,
    # exact path and parameters. Neither tenant DSN nor SQL comes from HTTP.
    proof={**claims,'actor':actor.id,'role':actor.role,'exp':int(time.time())+2,'path':f'/timbangan/api/v{version}/detail','contract':1,'params':{'id':ident}}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        r=await rr._KLIEN.get(f'/api/v{version}/detail',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':sig})
        if r.status_code!=200 or len(r.content)>1024*1024:return None
        return codec(r.json(),ident,version)
    except (httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,InvalidOperation):return None

async def metadata():
    async with sesi_db() as db:
        names={j.kode:j.nama for j in await service.daftar_jenis(db,hanya_aktif=False)}
        values=await service.setelan.semua(db)
        return names,values['jam_kunci_otomatis']
