"""One direct-PG Rust read per form; no per-query RPC or persistent projection."""
import os,json,time,base64,hashlib,hmac
from uuid import uuid4
from datetime import timedelta,date
import httpx
from app.timbangan import riwayat_rust as reader,service,sopir,logic,master_baca
from app.timbangan.db import sekarang
PATH='/timbangan/api/v1/pengiriman-ui/formulir'

def parameters(akun,now):
    device=(akun.perangkat_kode or'P0')[:8].upper()
    prefix=f"{service.AWALAN_KODE[logic.KELUAR]}-{now.date():%Y%m%d}-{device}-"
    return {'actor':{'id':akun.id,'role':akun.role,'token_version':akun.token_version},'batas_hari':(now.date()-timedelta(days=180)).isoformat(),'kode_prefix':prefix}

def project(raw,params,now):
    if not isinstance(raw,dict)or set(raw)!={'contract','jenis','kendaraan_sejarah','kendaraan_master','sopir','aliases','nomor_terpakai'}or type(raw['contract'])is not int or raw['contract']!=1:raise ValueError('Shipping reader contract')
    row=raw['jenis']
    from dataclasses import fields
    if not isinstance(row,dict):raise ValueError('Missing shipping rule')
    rule=master_baca._aturan({f.name:row[f.name]for f in fields(logic.AturanJenis)})
    if rule.kode!='PENGIRIMAN'or rule.arah!=logic.KELUAR:raise ValueError('Wrong shipping rule')
    return dict(rule=rule,**display_local(raw,params,now))

def display_local(raw,params,now):
    for key in ('kendaraan_sejarah','kendaraan_master','sopir','aliases','nomor_terpakai'):
        if not isinstance(raw[key],list):raise ValueError('Wrong reader list')
    if len(raw['kendaraan_sejarah'])>200:raise ValueError('History bound changed')
    vehicles=[];seen=set()
    for item in raw['kendaraan_sejarah']:
        if not isinstance(item,dict)or set(item)!={'id','nomor_polisi','nama_sopir','tanggal'}or type(item['id'])is not int or item['id']<=0 or not isinstance(item['nomor_polisi'],str)or not(item['nama_sopir']is None or isinstance(item['nama_sopir'],str)):raise ValueError('History shape')
        date.fromisoformat(item['tanggal'])
        try:plate=service._format_nopol(item['nomor_polisi'])
        except service.LayananError:continue
        if plate in seen:continue
        seen.add(plate);name=item['nama_sopir']
        vehicles.append(dict(nomor_polisi=plate,sopir_terakhir=(name or None)if not sopir.nama_pengganti(name)else None))
    for item in raw['kendaraan_master']:
        if not isinstance(item,dict)or set(item)!={'nomor_polisi'}or not isinstance(item['nomor_polisi'],str):raise ValueError('Vehicle shape')
        try:plate=service._format_nopol(item['nomor_polisi'])
        except service.LayananError:continue
        if not plate or plate in seen:continue
        seen.add(plate);vehicles.append(dict(nomor_polisi=plate,sopir_terakhir=None))
    aliases={}
    for item in raw['aliases']:
        if not isinstance(item,dict)or set(item)!={'sopir_id','nama'}or type(item['sopir_id'])is not int or not isinstance(item['nama'],str):raise ValueError('Alias shape')
        aliases.setdefault(item['sopir_id'],[]).append(item['nama'])
    drivers=[]
    for item in raw['sopir']:
        if not isinstance(item,dict)or set(item)!={'id','nama'}or type(item['id'])is not int or not isinstance(item['nama'],str):raise ValueError('Driver shape')
        if not sopir.nama_pengganti(item['nama']):drivers.append(dict(nama=item['nama'],alias=aliases.get(item['id'],[])))
    drivers.sort(key=lambda s:sopir.normalisasi_nama(s['nama'])[1])
    if any(not isinstance(code,str)for code in raw['nomor_terpakai']):raise ValueError('Preview codes shape')
    used=set(raw['nomor_terpakai']);number=len(used)+1;prefix=params['kode_prefix']
    while f'{prefix}{number:03d}'in used:number+=1
    return dict(kendaraan=vehicles,sopir=drivers,kode=f'{prefix}{number:03d}',kunci=str(uuid4()),waktu=now)

async def baca(db,akun):
    if(os.getenv('TERAFLOW_RUST_PENGIRIMAN_FORM','0')!='1'or not reader._aktif()or reader._KLIEN is None or reader._KUNCI is None or reader._PROSES is None or reader._PROSES.returncode is not None or db.get_bind().dialect.name!='postgresql'or db.in_transaction()or db.new or db.dirty or db.deleted):return None
    bind=db.get_bind();isolation=bind.get_execution_options().get('isolation_level')or getattr(bind.dialect,'default_isolation_level',None)
    if isolation!='READ COMMITTED'or type(akun.token_version)is not int or akun.token_version<=0:return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    now=sekarang();params=parameters(akun,now)
    proof={**claims,'actor':akun.id,'role':akun.role,'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':'),allow_nan=False).encode()).decode().rstrip('=')
    if len(encoded)>16384:return None
    signature=base64.urlsafe_b64encode(hmac.new(reader._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        async with reader._KLIEN.stream('GET','/api/v1/pengiriman-form',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':signature})as response:
            if response.status_code!=200:return None
            body=bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body)>1024*1024:return None
            return project(json.loads(body),params,now)
    except(httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,AttributeError):return None
