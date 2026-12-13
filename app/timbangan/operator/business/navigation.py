"""Allowlisted GET return destination; never changes writer redirects."""
from urllib.parse import urlsplit,parse_qs,urlencode
from app.timbangan.antrean.business.services import TrukFilter,FilterTidakSah

def kembali_truk(value: str) -> str | None:
    try:
        u=urlsplit(value)
        if (u.scheme or u.netloc or u.path!="/timbangan/tiket" or u.fragment
            or "\\" in value or any(ord(c)<32 for c in value)):
            return None
        q=parse_qs(u.query,keep_blank_values=True,max_num_fields=30)
        if any(len(v)!=1 for v in q.values()) or q.get("tab",["truk"])!=["truk"]:
            return None
        f=TrukFilter(int(q.get("halaman",["1"])[0]),int(q.get("batas",["20"])[0]),q.get("q",[""])[0]).validasi()
        posisi=int(q.get("posisi",["0"])[0])
        if not 0<=posisi<=2**31-1:return None
        p={"tab":"truk","q":f.cari,"kegiatan":q.get("kegiatan",[""])[0],"batas":f.ukuran,"halaman":f.halaman}
        if posisi:p["posisi"]=posisi
        if q.get("mode")==["native"]:p["mode"]="native"
        return "/timbangan/tiket?"+urlencode(p)
    except (TypeError,ValueError,FilterTidakSah):return None
