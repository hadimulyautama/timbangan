"""Compatibility boundary: canonical TeraFlow readers and the private Rust RPC.
No independent shipping/master SQL is copied here. Never carries a snapshot
between HTTP requests and never writes a business row.
"""
from __future__ import annotations
import base64, hashlib, hmac, json, os, time
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo
from app.config import settings
from pathlib import Path
from functools import lru_cache
import httpx
from sqlalchemy import text
from app.timbangan import service, riwayat_rust
from app.timbangan.db import sesi_db, berzona
from app.timbangan.antrean.business.services import Filter

# The direct reader only applies to these exact canonical rule/model sources.
# A later business-rule deployment safely falls back until parity is reviewed.
_SOURCE_HASHES = {'service.py': 'b5e383a3ab1ea246b3ada1b715c1f0487c365646a2ead57e481fd23401716b18', 'models.py': '34bbf8b58ddc7ddf595798c666b9bf5925cc8c3a94b66ce58e0060057665713e', 'pengiriman.py': '9b4e90ca9d39169f02f827c141a00d1c40063d2a8817330f5df97ba0507aab40', 'logic.py': '5295362897fa1de0a9c772ad3247e45e82d904c7dc3ae00e9510edd781a37aca'}

@lru_cache(maxsize=1)
def sumber_cocok():
    root=Path(__file__).resolve().parents[2]
    try:return bool(_SOURCE_HASHES) and all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in _SOURCE_HASHES.items())
    except OSError:return False

def _codec(data,f):
    if not isinstance(data,dict) or set(data)!={"total","truk","partai","halaman","ukuran","baris"}:raise ValueError("Kontrak berbeda")
    for k in ("total","truk","partai","halaman","ukuran"):
        if type(data[k]) is not int or data[k]<0:raise ValueError("Jumlah tidak sah")
    last=max(1,(data['total']+f.ukuran-1)//f.ukuran)
    if data['halaman']!=min(f.halaman,last) or data['ukuran']!=f.ukuran or data['partai']!=data['total']:raise ValueError("Halaman berbeda")
    rows=data['baris'];ids=set();prev=None
    if not isinstance(rows,list) or len(rows)!=min(f.ukuran,max(0,data['total']-(data['halaman']-1)*f.ukuran)):raise ValueError("Baris berbeda")
    from datetime import datetime
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"id","kode","pihak","jenis_kode","arah","jasa","berat_kg","waktu","langkah"}:raise ValueError("Tiket berbeda")
        if type(row['id']) is not int or row['id']<=0 or row['id'] in ids or type(row['langkah']) is not int or row['langkah']<0 or type(row['jasa']) is not bool:raise ValueError("Identitas berbeda")
        ids.add(row['id'])
        if not all(isinstance(row[k],str) for k in ('kode','pihak','jenis_kode','arah','berat_kg','waktu')):raise ValueError("Nilai berbeda")
        weight=Decimal(row['berat_kg'])
        if not weight.is_finite():raise ValueError("Bobot tidak sah")
        # PostgreSQL text timestamps and Native ISO both become one API format.
        stamp=berzona(datetime.fromisoformat(row['waktu'])).astimezone(ZoneInfo(settings.app_timezone))
        key=(stamp,row['id'])
        if prev is not None and key<prev:raise ValueError("Urutan berbeda")
        prev=key;row['waktu']=stamp.isoformat();row['berat_kg']=str(weight.quantize(Decimal('0.001')))
    return data

async def rust(actor,f):
    rr=riwayat_rust
    if (f.cari or not sumber_cocok() or os.environ.get('TERAFLOW_RUST_ANTREAN','1')!='1'
        or not rr._aktif() or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None):return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    proof={**claims,"actor":actor.id,"role":actor.role,"exp":int(time.time())+2,
           "path":"/timbangan/api/v1/antrean/partai","contract":1,"params":{"halaman":f.halaman,"ukuran":f.ukuran}}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        response=await rr._KLIEN.get('/api/v1/antrean/partai',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':sig})
        if response.status_code!=200 or len(response.content)>512*1024:return None
        return _codec(response.json(),f)
    except (httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,InvalidOperation):return None

async def native(f):
    async with sesi_db() as db:
        if db.get_bind().dialect.name=='postgresql':
            await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
            await db.execute(text("SET TRANSACTION READ ONLY"))
        counts=await service.jumlah_antrean(db)
        total=await service.hitung_antrean(db,'partai',cari=f.cari)
        page=min(f.halaman,max(1,(total+f.ukuran-1)//f.ukuran))
        rows=await service.halaman_antrean(db,'partai',batas=f.ukuran,offset=(page-1)*f.ukuran,cari=f.cari)
        data={'total':total,**counts,'halaman':page,'ukuran':f.ukuran,'baris':[
            {'id':b.trx.id,'kode':b.trx.kode,'pihak':b.pihak_tampil,'jenis_kode':b.trx.jenis_kode,'arah':b.trx.arah,
             'jasa':bool(b.trx.jasa),'berat_kg':str(Decimal(str(b.trx.timbang1_kg or 0)).quantize(Decimal('0.001'))),
             'waktu':berzona(b.trx.timbang1_waktu or b.trx.timbang1_waktu_sistem or b.trx.created_at).astimezone(ZoneInfo(settings.app_timezone)).isoformat(),'langkah':len(b.trx.penimbangan)} for b in rows]}
        # Filtered total may differ from the complete Partai tab count.
        return data

async def katalog():
    async with sesi_db() as db:
        return {j.kode:j.nama for j in await service.daftar_jenis(db,hanya_aktif=False)}


def _codec_truk(data, f):
    """Separate truck whitelist; never relax the released Partai contract."""
    from datetime import datetime
    if not isinstance(data,dict) or set(data)!={'total','truk','partai','halaman','ukuran','baris'}:
        raise ValueError('Kontrak Truk berbeda')
    for key in ('total','truk','partai','halaman','ukuran'):
        if type(data[key]) is not int or data[key]<0:raise ValueError('Jumlah Truk tidak sah')
    last=max(1,(data['total']+f.ukuran-1)//f.ukuran)
    if data['total']!=data['truk'] or data['halaman']!=min(f.halaman,last) or data['ukuran']!=f.ukuran:
        raise ValueError('Halaman Truk berbeda')
    rows=data['baris'];ids=set();previous=None
    if not isinstance(rows,list) or len(rows)!=min(f.ukuran,max(0,data['total']-(data['halaman']-1)*f.ukuran)):
        raise ValueError('Baris Truk berbeda')
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'id','kode','pihak','jenis_kode','arah','jasa','nomor_polisi','waktu','waktu_sistem'}:
            raise ValueError('Tiket Truk berbeda')
        if type(row['id']) is not int or row['id']<=0 or row['id'] in ids or type(row['jasa']) is not bool:
            raise ValueError('Identitas Truk berbeda')
        if not all(isinstance(row[k],str) for k in ('kode','pihak','jenis_kode','arah','waktu')):
            raise ValueError('Nilai Truk berbeda')
        if row['arah'] in ('KELUAR','TRANSFER') or any(row[k] is not None and not isinstance(row[k],str) for k in ('nomor_polisi','waktu_sistem')):
            raise ValueError('Truk terintegrasi atau nilai tidak sah')
        stamp=berzona(datetime.fromisoformat(row['waktu'])).astimezone(ZoneInfo(settings.app_timezone))
        key=(stamp,row['id'])
        if previous is not None and key<previous:raise ValueError('Urutan Truk berbeda')
        previous=key;ids.add(row['id']);row['waktu']=stamp.isoformat()
        if row['waktu_sistem'] is not None:
            row['waktu_sistem']=berzona(datetime.fromisoformat(row['waktu_sistem'])).astimezone(ZoneInfo(settings.app_timezone)).isoformat()
    return data


def _truk_tanpa_filter(f,kegiatan):
    # Activity and search remain the canonical Native query, including literal
    # %, _, compacted plates, historical names and shipping recipient matches.
    return not f.cari and not kegiatan


async def rust_truk(actor,f,kegiatan=''):
    rr=riwayat_rust
    if (not _truk_tanpa_filter(f,kegiatan) or not sumber_cocok() or os.environ.get('TERAFLOW_RUST_ANTREAN','1')!='1'
        or not rr._aktif() or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None):return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    proof={**claims,'actor':actor.id,'role':actor.role,'exp':int(time.time())+2,
           'path':'/timbangan/api/v1/antrean/truk','contract':1,'params':{'halaman':f.halaman,'ukuran':f.ukuran}}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        response=await rr._KLIEN.get('/api/v1/antrean/truk',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':sig})
        if response.status_code!=200 or len(response.content)>512*1024:return None
        return _codec_truk(response.json(),f)
    except (httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError):return None


async def daftar_truk(actor,f,kegiatan=''):
    """One bounded page; existing Native owns labels, activity and idle rules.

    Rust counts/list share one snapshot. Native fallback also counts/lists in
    one snapshot. Auxiliary Native choices/settings are current-request reads;
    no snapshot or result is retained between HTTP requests.
    """
    from datetime import datetime
    from types import SimpleNamespace
    data=await rust_truk(actor,f,kegiatan)
    reader='laravel-rust' if data is not None else 'native'
    async with sesi_db() as db:
        if db.get_bind().dialect.name=='postgresql':
            await db.connection(execution_options={'isolation_level':'REPEATABLE READ'})
            await db.execute(text('SET TRANSACTION READ ONLY'))
        if data is None:
            counts=await service.jumlah_antrean(db)
            total=await service.hitung_antrean(db,'truk',cari=f.cari,kegiatan=kegiatan)
            page=min(f.halaman,max(1,(total+f.ukuran-1)//f.ukuran))
            rows=await service.halaman_antrean(db,'truk',batas=f.ukuran,offset=(page-1)*f.ukuran,cari=f.cari,kegiatan=kegiatan)
            data={'total':total,**counts,'halaman':page,'ukuran':f.ukuran,'baris':[
                {'id':b.trx.id,'kode':b.trx.kode,'pihak':b.pihak_tampil,'jenis_kode':b.trx.jenis_kode,
                 'arah':b.trx.arah,'jasa':bool(b.trx.jasa),'nomor_polisi':b.trx.nomor_polisi,
                 'waktu':berzona(b.trx.timbang1_waktu or b.trx.timbang1_waktu_sistem or b.trx.created_at).astimezone(ZoneInfo(settings.app_timezone)).isoformat(),
                 'waktu_sistem':berzona(b.trx.timbang1_waktu_sistem).astimezone(ZoneInfo(settings.app_timezone)).isoformat() if b.trx.timbang1_waktu_sistem is not None else None}
                for b in rows]}
        idle_rows=[SimpleNamespace(trx=SimpleNamespace(id=r['id'],timbang1_waktu_sistem=datetime.fromisoformat(r['waktu_sistem']) if r['waktu_sistem'] is not None else None)) for r in data['baris']]
        data['menganggur']=sorted(await service.id_menganggur_pada_halaman(db,idle_rows))
        data['pilihan_kegiatan']=await service.kegiatan_antrean(db)
        names={j.kode:j.nama for j in await service.daftar_jenis(db,hanya_aktif=False)}
    return data,reader,names
