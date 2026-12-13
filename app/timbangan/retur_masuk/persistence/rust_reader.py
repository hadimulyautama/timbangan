"""One direct-PG Rust read per form; no per-query RPC or persistent projection."""
import os,json,time,base64,hashlib,hmac
from uuid import uuid4
from datetime import timedelta,date
import httpx
from app.timbangan import riwayat_rust as reader,service,sopir,logic,master_baca
from app.timbangan.db import sekarang
PATH='/timbangan/api/v1/retur-masuk/pendukung'
OUT_PATH='/timbangan/api/v1/retur-keluar/pendukung'

def parameters(akun,now,*,direction=logic.RETUR_MASUK):
    if direction not in (logic.RETUR_MASUK,logic.RETUR_KELUAR):raise ValueError("Unsupported return direction")
    device=(akun.perangkat_kode or'P0')[:8].upper()
    prefix=f"{service.AWALAN_KODE[direction]}-{now.date():%Y%m%d}-{device}-"
    return {'actor':{'id':akun.id,'role':akun.role,'token_version':akun.token_version},'batas_hari':(now.date()-timedelta(days=180)).isoformat(),'kode_prefix':prefix}

def project(raw,params,now):
    keys={'contract','kendaraan_sejarah','kendaraan_master','sopir','aliases','nomor_terpakai'}
    if not isinstance(raw,dict) or set(raw)!=keys or type(raw['contract']) is not int or raw['contract']!=1:raise ValueError('Retur local contract')
    from app.timbangan.pengiriman_ui.persistence.rust_reader import display_local
    return display_local(raw,params,now)

async def baca(db,akun,*,direction=logic.RETUR_MASUK):
    if direction not in (logic.RETUR_MASUK,logic.RETUR_KELUAR):return None
    outgoing=direction==logic.RETUR_KELUAR
    flag='TERAFLOW_RUST_RETUR_KELUAR' if outgoing else 'TERAFLOW_RUST_RETUR_MASUK'
    path=OUT_PATH if outgoing else PATH
    endpoint='/api/v1/retur-keluar-form' if outgoing else '/api/v1/retur-form'
    if(os.getenv(flag,'0')!='1'or not reader._aktif()or reader._KLIEN is None or reader._KUNCI is None or reader._PROSES is None or reader._PROSES.returncode is not None or db.get_bind().dialect.name!='postgresql'or db.in_transaction()or db.new or db.dirty or db.deleted):return None
    bind=db.get_bind();isolation=bind.get_execution_options().get('isolation_level')or getattr(bind.dialect,'default_isolation_level',None)
    if isolation!='READ COMMITTED'or type(akun.token_version)is not int or akun.token_version<=0:return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    now=sekarang();params=parameters(akun,now,direction=direction)
    proof={**claims,'actor':akun.id,'role':akun.role,'exp':int(time.time())+2,'path':path,'contract':1,'params':params}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':'),allow_nan=False).encode()).decode().rstrip('=')
    if len(encoded)>16384:return None
    signature=base64.urlsafe_b64encode(hmac.new(reader._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        async with reader._KLIEN.stream('GET',endpoint,headers={'x-riwayat-proof':encoded,'x-riwayat-signature':signature})as response:
            if response.status_code!=200:return None
            body=bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body)>1024*1024:return None
            return project(json.loads(body),params,now)
    except(httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,AttributeError):return None
