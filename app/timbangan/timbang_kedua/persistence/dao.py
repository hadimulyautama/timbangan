"""Decode only the bounded stored projection; transient ORM values are never added to a session."""
from datetime import datetime
from decimal import Decimal
from app.timbangan.models import TimbanganTransaksi,TimbanganMuatan
from app.timbangan.service import BarisTransaksi
from ..business.services import supported
FIELDS=('id','kode','arah','jenis_kode','cara_timbang','jasa','supplier_id','pelanggan_id','status_tiket','status_transaksi','nomor_polisi','nama_sopir','timbang1_kg','timbang2_kg','timbang1_waktu','catatan','terkunci','created_at','aturan_snapshot')
MUATAN=('urutan','jenis_kode','jumlah_karung','tara_per_karung_kg','tara_standar_id','berat_acuan_kg','nomor_acuan','catatan')

def decode(raw,ident):
    if not isinstance(raw,dict) or set(raw)!={'state','ticket'} or raw['state'] not in ('missing','native','form'):raise ValueError('Kontrak formulir berbeda')
    if raw['state']!='form':
        if raw['ticket'] is not None:raise ValueError('Fallback membawa data')
        return raw['state'],None
    t=raw['ticket']
    if not isinstance(t,dict) or set(t)!=set(FIELDS+('pihak','muatan')) or type(t['id'])is not int or t['id']!=ident:raise ValueError('Identitas formulir berbeda')
    data={k:t[k] for k in FIELDS}
    for k in ('jasa','terkunci'):
        if type(data[k])is not bool:raise ValueError('Penanda berbeda')
    for k in ('supplier_id','pelanggan_id'):
        if data[k] is not None and (type(data[k]) is not int or data[k]<=0):raise ValueError('Identitas pihak berbeda')
    for k in ('timbang1_kg','timbang2_kg'):
        v=data[k]
        if v is not None:
            if not isinstance(v,str) or not Decimal(v).is_finite():raise ValueError('Bobot berbeda')
            data[k]=float(Decimal(v))
    for k in ('timbang1_waktu','created_at'):
        if data[k] is not None:data[k]=datetime.fromisoformat(data[k])
    for k in set(FIELDS)-{'id','jasa','supplier_id','pelanggan_id','terkunci','timbang1_kg','timbang2_kg','timbang1_waktu','created_at'}:
        if data[k] is not None and not isinstance(data[k],str):raise ValueError('Teks berbeda')
    if t['pihak'] is not None and not isinstance(t['pihak'],str):raise ValueError('Pihak berbeda')
    rows=t['muatan']
    if not isinstance(rows,list) or len(rows)>1:raise ValueError('Muatan di luar kontrak')
    muatan=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!=set(MUATAN):raise ValueError('Muatan berbeda')
        row=dict(row)
        for k in ('urutan','jumlah_karung'):
            if type(row[k])is not int or row[k]<0:raise ValueError('Jumlah berbeda')
        if row['tara_standar_id'] is not None and(type(row['tara_standar_id'])is not int or row['tara_standar_id']<=0):raise ValueError('Sampling berbeda')
        for k in ('tara_per_karung_kg','berat_acuan_kg'):
            if not isinstance(row[k],str) or not Decimal(row[k]).is_finite():raise ValueError('Bobot muatan berbeda')
            row[k]=float(Decimal(row[k]))
        for k in ('jenis_kode','nomor_acuan','catatan'):
            if row[k] is not None and not isinstance(row[k],str):raise ValueError('Teks muatan berbeda')
        muatan.append(TimbanganMuatan(**row))
    trx=TimbanganTransaksi(**data,pengiriman_pk_id=None,pengiriman_snapshot=None,lintasan_transfer=None,muatan=muatan)
    if not supported(trx):raise ValueError('Tiket di luar cakupan')
    return 'form',BarisTransaksi(trx,t['pihak'])
