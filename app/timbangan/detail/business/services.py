"""Kontrak rincian dan tujuan kembali. Tidak mengakses HTTP/database."""
from typing import Protocol
from urllib.parse import urlsplit, parse_qs, urlencode

class Repository(Protocol):
    async def baca(self, ident: int): ...
    async def metadata(self): ...

class Policy(Protocol):
    def permits(self,ticket,actor,lock): ...

def kembali(value: str, ident: int | None = None, *, allow_home=False) -> str:
    default='/timbangan/transaksi'
    try:
        u=urlsplit(value)
        # Riwayat Native memberi jangkar posisi pada tiket mandiri selesai.
        # V3 hanya meneruskan jangkar tiket yang benar-benar sedang dibaca;
        # pemanggil lama dan fragmen lain tetap mengikuti pagar sebelumnya.
        posisi = bool(type(ident) is int and ident > 0 and u.path == '/timbangan/transaksi' and u.fragment == f'rh-tiket-{ident}')
        if u.scheme or u.netloc or (u.fragment and not posisi) or '\\' in value or any(ord(c)<32 for c in value):return default
        if u.path=='/timbangan/tiket':
            from app.timbangan.antrean.business.services import tujuan_kembali
            return tujuan_kembali(value)
        if u.path=='/timbangan/' and allow_home and not u.query and not u.fragment:return u.path
        if u.path not in ('/timbangan/transaksi','/timbangan/laporan','/timbangan/monitoring'):return default
        # Preserve the canonical list's filters and position without accepting
        # a different destination or HTML. Existing list validates every value.
        q=parse_qs(u.query,keep_blank_values=True,max_num_fields=30)
        if len(u.query)>2000:return default
        return u.path+('?' + urlencode(q,doseq=True) if q else '')+('#'+u.fragment if posisi else '')
    except (ValueError,TypeError):return default

async def baca(repo:Repository,actor,ident:int,scope:str,expected:str|None,policy:Policy|None=None):
    if actor is None:raise PermissionError('Sesi diperlukan.')
    if type(ident) is not int or not 1<=ident<=2147483647:raise ValueError('Nomor tiket tidak sah.')
    if expected and expected!=scope:
        from app.timbangan.antrean.business.services import SesiBerubah
        raise SesiBerubah('Sesi berubah. Muat ulang rincian.')
    raw,reader=await repo.baca(ident)
    permits={}
    if raw['state']=='detail':
        names,lock=await repo.metadata()
        raw['ticket']={**raw['ticket'],'jenis':names.get(raw['ticket']['jenis_kode'],raw['ticket']['jenis_kode'])}
        if policy is None:raise PermissionError('Policy diperlukan.')
        permits=policy.permits(raw['ticket'],actor,lock)
    return raw,reader,permits

from dataclasses import dataclass
from app.timbangan.antrean.business.services import Actor
@dataclass(frozen=True)
class TransferActor(Actor):
    token_version:int
