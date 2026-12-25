"""Bounded read-only Rust projection. Unsupported history keeps the whole Native page."""
import os,json,time,base64,hashlib,hmac
from pathlib import Path
from functools import lru_cache
from decimal import Decimal,InvalidOperation
import httpx
from app.timbangan import riwayat_rust as rr,lintasan_transfer
from . import dao
PATH='/timbangan/api/v1/detail-transfer'
_FIELDS={'lintasan_data','pihak_nama','perangkat_kode','petugas1','petugas2','petugas_cetak'}
_SOURCE_HASHES={'rincian_transfer.py': '4c17923139c81c089d789d70bade7ef34d0a3c5fbc611ddac91f59a146181b58', 'lintasan_transfer.py': 'f654b035723d338fe2b9e691957a684515abbd6261097bc9e67fa093cd5d3532'}
@lru_cache(maxsize=1)
def sumber_cocok():
    root=Path(__file__).resolve().parents[2]
    try:return dao.sumber_cocok() and all(hashlib.sha256((root/k).read_bytes()).hexdigest()==v for k,v in _SOURCE_HASHES.items())
    except OSError:return False

def decode(raw,ident):
    if not isinstance(raw,dict) or set(raw)!={'state','ticket'}:raise ValueError('Kontrak transfer berbeda')
    if raw['state']!='detail':return dao.codec(raw,ident,3)
    t=raw['ticket']
    if not isinstance(t,dict) or not isinstance(t.get('transfer'),dict):raise ValueError('Lintasan belum tersedia')
    extra=t['transfer']
    if set(extra)!=_FIELDS:raise ValueError('Field lintasan berbeda')
    common={k:v for k,v in t.items() if k!='transfer'}
    common=dao.codec({'state':'detail','ticket':common},ident,3,transfer=True)['ticket']
    if any(extra[k] is not None and not isinstance(extra[k],str) for k in ('pihak_nama','perangkat_kode','petugas1','petugas2')):raise ValueError('Metadata transfer berbeda')
    snapshot=extra['lintasan_data']
    if snapshot:
        if not isinstance(snapshot,dict) or set(snapshot)!={'versi','asal','tujuan'} or type(snapshot['versi'])is not int or snapshot['versi']!=1:raise ValueError('Snapshot transfer berbeda')
        if not isinstance(snapshot['asal'],dict) or not isinstance(snapshot['tujuan'],dict):raise ValueError('Lokasi transfer berbeda')
        if any(not isinstance(snapshot[k].get('nama'),str) for k in ('asal','tujuan')):raise ValueError('Nama lokasi berbeda')
        # This is the existing stored display contract; no current master remapping.
        label=lintasan_transfer.teks(snapshot)
    elif snapshot is not None and snapshot!={}:raise ValueError('Snapshot tidak sah')
    else:label=extra['pihak_nama'] or 'Belum tercatat'
    prints=extra['petugas_cetak']
    if not isinstance(prints,list) or len(prints)!=len(common['cetak']):raise ValueError('Jejak cetak berbeda')
    for p,c in zip(prints,common['cetak']):
        if not isinstance(p,dict) or set(p)!={'urutan','nama'} or type(p['urutan'])is not int or p['urutan']!=c['urutan'] or(p['nama']is not None and not isinstance(p['nama'],str)):raise ValueError('Petugas cetak berbeda')
    saved=common['status_tiket']=='SELESAI'
    packaging=str(Decimal(common['total_tara_kg'])-Decimal(common['tara_lain_kg']or'0'))if saved and common['total_tara_kg']is not None else None
    transfer={'lintasan':label,'terstruktur':bool(snapshot),'kemasan':packaging,'karung':common['jumlah_karung']if saved else sum(m['jumlah_karung']for m in common['muatan']),'perangkat_kode':extra['perangkat_kode'],'petugas1':extra['petugas1'],'petugas2':extra['petugas2'],'petugas_cetak':prints}
    return {'state':'detail','ticket':{**common,'transfer':transfer}}

async def baca(ident,actor):
    fallback=({'state':'native','ticket':None},'native')
    if os.getenv('TERAFLOW_REACT_DETAIL_TRANSFER','0')!='1' or os.getenv('TERAFLOW_RUST_DETAIL_TRANSFER','0')!='1' or not sumber_cocok() or not rr._aktif() or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None:return fallback
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims or type(actor.token_version)is not int or actor.token_version<=0:return fallback
    params={'id':ident,'actor':{'id':actor.id,'role':actor.role,'token_version':actor.token_version}}
    proof={**claims,'actor':actor.id,'role':actor.role,'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':'),allow_nan=False).encode()).decode().rstrip('=')
    if len(encoded)>16384:return fallback
    sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        async with rr._KLIEN.stream('GET','/api/v1/detail-transfer',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':sig})as response:
            if response.status_code!=200:return fallback
            data=bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data)>1024*1024:return fallback
            return decode(json.loads(data),ident),'laravel-rust'
    except(httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,InvalidOperation):return fallback
