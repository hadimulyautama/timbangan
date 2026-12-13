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

@dataclass(frozen=True)
class TrukFilter(Filter):
    """Native Truck search has no 200-character limit; Partai keeps its own."""
    def validasi(self):
        if (type(self.halaman) is not int or not 1 <= self.halaman <= 2**31-1
            or type(self.ukuran) is not int or self.ukuran not in (10,20,50,100)
            or not isinstance(self.cari,str)):
            raise FilterTidakSah("Ukuran atau halaman tidak sah.")
        return self

class Repository(Protocol):
    async def daftar(self, actor, f:Filter)->tuple[dict,str,dict]: ...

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


def navigasi(actor: Actor) -> list[dict]:
    nav=[{'href':'/timbangan/','label':'Beranda'},{'href':'/timbangan/tiket','label':'Tiket Aktif'}, {'href':'/timbangan/transaksi','label':'Riwayat'}]
    if actor.is_admin:nav.append({'href':'/timbangan/laporan','label':'Laporan'})
    nav.append({'href':'/timbangan/pengaturan','label':'Pengaturan'})
    return nav


def lengkapi_nama(data:dict, names:dict, labels:dict):
    for row in data['baris']:
        row['jenis']=names.get(row['jenis_kode'],row['jenis_kode'])
        key='JASA' if row['jasa'] else row['arah']
        row['kegiatan']=labels.get(key,key.lower())
    return data
