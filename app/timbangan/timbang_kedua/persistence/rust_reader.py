import os,json,time,base64,hashlib,hmac
from decimal import InvalidOperation
import httpx
from app.timbangan import riwayat_rust as rr
from app.timbangan.detail.persistence.dao import sumber_cocok
from .dao import decode
PATH='/timbangan/api/v1/timbang-kedua'
async def read(actor,ident):
    if os.getenv('TERAFLOW_RUST_TIMBANG_KEDUA','0')!='1' or not sumber_cocok() or not rr._aktif() or rr._KLIEN is None or rr._KUNCI is None or rr._PROSES is None or rr._PROSES.returncode is not None:return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims or type(actor.token_version)is not int or actor.token_version<=0:return None
    params={'id':ident,'actor':{'id':actor.id,'role':actor.role,'token_version':actor.token_version}}
    proof={**claims,'actor':actor.id,'role':actor.role,'exp':int(time.time())+2,'path':PATH,'contract':1,'params':params}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(',',':'),allow_nan=False).encode()).decode().rstrip('=')
    if len(encoded)>16384:return None
    signature=base64.urlsafe_b64encode(hmac.new(rr._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    try:
        async with rr._KLIEN.stream('GET','/api/v1/timbang-kedua',headers={'x-riwayat-proof':encoded,'x-riwayat-signature':signature})as response:
            if response.status_code!=200:return None
            body=bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body)>262144:return None
        state,baris=decode(json.loads(body),ident)
        if state=='native' or (baris is not None and baris.trx.jasa and os.getenv('TERAFLOW_RUST_TIMBANG_KEDUA_JASA','0')!='1'):return None
        if baris is not None and baris.trx.arah=='BEBAS' and os.getenv('TERAFLOW_RUST_TIMBANG_KEDUA_BEBAS','0')!='1':return None
        return (baris,)
    except(httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError,InvalidOperation):return None
