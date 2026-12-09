"""Read RPC only; transaksi TeraFlow selesai sebelum jaringan ke pemilik data."""
from decimal import Decimal,InvalidOperation
from pathlib import Path
from functools import lru_cache
import hashlib,os
from app.timbangan import pengiriman
from . import dao

FIELDS={'kiriman_id','kode_perintah','perangkat_kode','petugas1','petugas2','kelompok','total_acuan','tara_karung','petugas_cetak','tara_baris','_snapshot'}
ROW_FIELDS={'outgoing_item_id','perintah_id','kode_perintah','pelanggan_id','pelanggan','jenis_kode','nama','kualitas_id','merek_produk_id','packaging_material_id','package_size_id','satuan','jumlah','jumlah_karung','berat_kg','tara_per_karung_kg'}

_SOURCE_HASHES={'pengiriman.py': '9b4e90ca9d39169f02f827c141a00d1c40063d2a8817330f5df97ba0507aab40', 'rincian_keluar.py': '1f74cad71274787ed8f684239d6810bb9502a860b2dc2af44f86d4a53b75aa4d'}
@lru_cache(maxsize=1)
def sumber_cocok():
    root=Path(__file__).resolve().parents[2]
    try:return dao.sumber_cocok() and all(hashlib.sha256((root/k).read_bytes()).hexdigest()==v for k,v in _SOURCE_HASHES.items())
    except OSError:return False

def decode(raw,ident):
    if not isinstance(raw,dict) or set(raw)!={'state','ticket'} or raw['state'] not in ('missing','native','detail'):raise ValueError('Kontrak pengiriman berbeda')
    if raw['state']!='detail':
        if raw['ticket'] is not None:raise ValueError('Fallback membawa data')
        return raw
    t=raw['ticket']
    if not isinstance(t,dict) or 'pengiriman' not in t:raise ValueError('Snapshot belum tersedia')
    shipping=t['pengiriman']
    if not isinstance(shipping,dict) or set(shipping)!=FIELDS:raise ValueError('Field snapshot berbeda')
    # Canonical stored snapshot validator; never calls muatan API or a writer.
    snapshot=pengiriman.cuplikan(shipping['_snapshot'])
    expected=pengiriman.kelompok(snapshot)
    if not isinstance(shipping['kelompok'],list) or len(shipping['kelompok'])!=len(expected):raise ValueError('Kelompok snapshot berbeda')
    for group,want in zip(shipping['kelompok'],expected):
        if set(group)!={'pelanggan_id','pelanggan','subtotal','baris'} or group['pelanggan_id']!=want['pelanggan_id'] or group['pelanggan']!=want['pelanggan']:raise ValueError('Pemilik snapshot berbeda')
        if Decimal(group['subtotal'])!=want['subtotal'] or not Decimal(group['subtotal']).is_finite():raise ValueError('Subtotal snapshot berbeda')
        if not isinstance(group['baris'],list) or len(group['baris'])!=len(want['baris']):raise ValueError('Baris snapshot berbeda')
        for row,source in zip(group['baris'],want['baris']):
            if set(row)!=ROW_FIELDS:raise ValueError('Field barang berbeda')
            # Canonical legacy snapshots allow some optional fields verbatim.
            # Their public DTO types remain strict; reject instead of sending
            # objects/bools to React or inventing a valid source identity.
            for key in ('outgoing_item_id','perintah_id','pelanggan_id','kualitas_id','merek_produk_id','packaging_material_id','package_size_id'):
                if row[key] is not None and (type(row[key]) is not int or row[key]<=0):raise ValueError('Tipe identitas barang berbeda')
            for key in ('kode_perintah','pelanggan','jenis_kode','nama','satuan'):
                if row[key] is not None and not isinstance(row[key],str):raise ValueError('Tipe teks barang berbeda')
            if type(row['jumlah_karung']) is not int:raise ValueError('Tipe jumlah karung berbeda')
            for key in ROW_FIELDS:
                if key in ('jumlah','berat_kg','tara_per_karung_kg'):
                    if not isinstance(row[key],(str,int,float)) or isinstance(row[key],bool) or not Decimal(str(row[key])).is_finite() or Decimal(str(row[key]))!=Decimal(str(source[key])):raise ValueError('Bobot barang berbeda')
                elif row[key]!=source.get(key):raise ValueError('Identitas barang berbeda')
    if shipping['kiriman_id']!=snapshot['kiriman_id'] or Decimal(shipping['total_acuan'])!=sum(p['subtotal'] for p in expected):raise ValueError('Total snapshot berbeda')
    if type(t.get('id')) is not int or t['id']!=ident or t.get('arah')!='KELUAR' or t.get('cara_timbang')!='DUA_KALI' or t.get('status_tiket')!='SELESAI' or t.get('status_transaksi')!='AKTIF' or t.get('pemeriksaan') is not None:raise ValueError('Tiket di luar cakupan')
    # Validate all common stored fields using V3 codec without relaxing it.
    common={k:v for k,v in t.items() if k!='pengiriman'}
    validation={**common,'arah':'BEBAS'}
    dao.codec({'state':'detail','ticket':validation},ident,3)
    for k in ('timbang1_waktu','timbang2_waktu','timbang2_waktu_sistem','created_at'):common[k]=validation[k]
    if shipping['tara_karung'] is not None and (not Decimal(shipping['tara_karung']).is_finite() or Decimal(shipping['tara_karung'])!=Decimal(t['total_tara_kg'])-Decimal(t['tara_lain_kg'] or '0')):raise ValueError('Tara snapshot berbeda')
    if not isinstance(shipping['tara_baris'],list) or len(shipping['tara_baris'])!=len(t['muatan']):raise ValueError('Tara barang berbeda')
    for row,source in zip(shipping['tara_baris'],t['muatan']):
        if set(row)!={'urutan','total'} or row['urutan']!=source['urutan'] or Decimal(row['total'])!=Decimal(source['jumlah_karung'])*Decimal(source['tara_per_karung_kg']):raise ValueError('Tara barang berbeda')
    if any(shipping[k] is not None and not isinstance(shipping[k],str) for k in ('kode_perintah','perangkat_kode','petugas1','petugas2')):raise ValueError('Metadata teks berbeda')
    prints=shipping['petugas_cetak']
    if not isinstance(prints,list) or len(prints)!=len(t['cetak']):raise ValueError('Petugas cetak berbeda')
    for row,source in zip(prints,t['cetak']):
        if not isinstance(row,dict) or set(row)!={'urutan','nama'} or type(row['urutan']) is not int or row['urutan']!=source['urutan'] or (row['nama'] is not None and not isinstance(row['nama'],str)):raise ValueError('Petugas cetak berbeda')
    safe={k:v for k,v in shipping.items() if k!='_snapshot'}
    return {'state':'detail','ticket':{**common,'pengiriman':safe}}

async def baca(ident,actor):
    import base64,hashlib,hmac,json,time
    import httpx
    from app.timbangan import riwayat_rust as rr
    from hmu_identitas.ruang_data import klaim_sesi
    if os.getenv('TERAFLOW_REACT_DETAIL_PENGIRIMAN','1')!='1' or not sumber_cocok() or not rr._aktif() or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None:return {'state':'native','ticket':None},'native'
    claims=klaim_sesi()
    if not claims:return {'state':'native','ticket':None},'native'
    proof={**claims,'actor':actor.id,'role':actor.role,'exp':int(time.time())+2,'path':'/timbangan/api/v1/detail-pengiriman','contract':1,'params':{'id':ident}}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':')).encode()).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        response=await rr._KLIEN.get('/api/v1/detail-pengiriman',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':sig})
        if response.status_code!=200 or len(response.content)>1024*1024:return {'state':'native','ticket':None},'native'
        return decode(response.json(),ident),'laravel-rust'
    except (httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,InvalidOperation):return {'state':'native','ticket':None},'native'
