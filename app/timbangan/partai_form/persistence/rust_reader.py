"""Signed read-only Partai snapshot; canonical Native policy remains authoritative."""
import os,json,time,base64,hashlib,hmac
from datetime import datetime
from decimal import Decimal
import httpx
from app.timbangan import riwayat_rust as reader
from app.timbangan.detail.persistence.dao import sumber_cocok
PATH='/timbangan/api/v1/partai-form/pendukung'
TICKET={'id','kode','jenis_kode','status_tiket','aturan_snapshot','pihak','total','jumlah_karung','langkah'}
def codec(raw,ident):
    if not isinstance(raw,dict) or set(raw)!={'state','ticket'}:raise ValueError('Partai contract')
    if raw['state'] in ('native','missing'):
        if raw['ticket'] is not None:raise ValueError('Fallback payload')
        return raw
    t=raw['ticket']
    if raw['state']!='partai' or not isinstance(t,dict) or set(t)!=TICKET or type(t['id']) is not int or t['id']!=ident:raise ValueError('Partai identity')
    if t['status_tiket'] not in ('TERBUKA','SELESAI','DITUTUP_PAKSA'):raise ValueError('Partai state')
    if any(not isinstance(t[k],str) for k in ('kode','jenis_kode','pihak','total','jumlah_karung')):raise ValueError('Partai scalar')
    if t['aturan_snapshot'] is not None and not isinstance(t['aturan_snapshot'],str):raise ValueError('Rule snapshot')
    if not Decimal(t['total']).is_finite() or not isinstance(t['langkah'],list):raise ValueError('Partai weights')
    previous=0
    for p in t['langkah']:
        if not isinstance(p,dict) or set(p)!={'urutan','berat_kg','waktu'} or type(p['urutan']) is not int or p['urutan']<=previous:raise ValueError('Partai order')
        previous=p['urutan']
        if not isinstance(p['berat_kg'],str) or not Decimal(p['berat_kg']).is_finite() or (p['waktu'] is not None and not isinstance(p['waktu'],str)):raise ValueError('Partai row')
        if p['waktu'] is not None:datetime.fromisoformat(p['waktu'])
    return raw

async def baca(db,akun,ident):
    if(os.getenv('TERAFLOW_RUST_PARTAI_FORM','0')!='1' or not sumber_cocok() or not reader._aktif()
       or reader._KLIEN is None or reader._KUNCI is None or reader._PROSES is None or reader._PROSES.returncode is not None
       or db.get_bind().dialect.name!='postgresql' or db.in_transaction() or db.new or db.dirty or db.deleted):return None
    bind=db.get_bind();isolation=bind.get_execution_options().get('isolation_level') or getattr(bind.dialect,'default_isolation_level',None)
    if isolation!='READ COMMITTED' or type(akun.token_version)is not int or akun.token_version<=0:return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    params={'actor':{'id':akun.id,'role':akun.role,'token_version':akun.token_version},'id':ident}
    proof={**claims,'actor':akun.id,'role':akun.role,'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':'),allow_nan=False).encode()).decode().rstrip('=')
    if len(encoded)>16384:return None
    signature=base64.urlsafe_b64encode(hmac.new(reader._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        async with reader._KLIEN.stream('GET','/api/v1/partai-form',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':signature})as response:
            if response.status_code!=200:return None
            body=bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body)>4*1024*1024:return None
            return codec(json.loads(body),ident)
    except(httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,AttributeError,ArithmeticError):return None
