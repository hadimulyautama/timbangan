"""Business input and repository contract; no HTTP, ORM or database types."""
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode

class FilterTidakSah(ValueError): pass
class SesiBerubah(ValueError): pass
@dataclass(frozen=True)
class Actor:
    id: int
    nama: str
    role: str
    role_label: str
    is_admin: bool

@dataclass(frozen=True)
class Filter:
    halaman: int = 1
    ukuran: int = 20
    cari: str = ""
    def validasi(self):
        if type(self.halaman) is not int or not 1 <= self.halaman <= 2**31-1 or type(self.ukuran) is not int or self.ukuran not in (10,20,50,100) or len(self.cari)>200:
            raise FilterTidakSah("Ukuran atau halaman tidak sah.")
        return self

class Repository(Protocol):
    async def daftar(self, actor, f:Filter)->tuple[dict,str]: ...

def tujuan_kembali(nilai: str) -> str:
    # Parse values, then rebuild a local canonical destination. Never redirect
    # using user-supplied origin/path, fragments, or unknown query fields.
    from urllib.parse import urlsplit, parse_qs
    default="/timbangan/tiket?tab=partai"
    if not nilai:return default
    try:u=urlsplit(nilai)
    except ValueError:return default
    if u.scheme or u.netloc or u.path!="/timbangan/tiket" or u.fragment:return default
    q=parse_qs(u.query)
    if q.get("tab")!=["partai"]:return default
    try:
        f=Filter(int(q.get("halaman",["1"])[0]),int(q.get("batas",["20"])[0]),q.get("q",[""])[0]).validasi()
        posisi=int(q.get("posisi",["0"])[0])
        if posisi<0:raise ValueError()
    except (ValueError,TypeError):return default
    return "/timbangan/tiket?"+urlencode({"tab":"partai","q":f.cari,"batas":f.ukuran,"halaman":f.halaman,**({"posisi":posisi} if posisi else {})})
