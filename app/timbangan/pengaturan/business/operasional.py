"""Proyeksi parameter tetap; tanpa HTTP, ORM, kalkulasi atau operasi tulis."""
from dataclasses import dataclass
from typing import Protocol,Sequence

KEYS=("kapasitas_jembatan_kg","kelipatan_tera_kg","kapasitas_timbangan_kecil_kg",
      "jam_kunci_otomatis","jam_tiket_menganggur","jam_mundur_maksimum","maks_foto_mb")
@dataclass(frozen=True)
class Parameter:
    kunci:str
    nama:str
    satuan:str
    arti:str
    env:str
    asal:str
    angka:str
    nilai:str
    bawaan:str
    batas:str

class Reader(Protocol):
    async def parameters(self)->Sequence[Parameter]:...

async def read(reader:Reader,*,editable:bool,admin:bool)->dict:
    rows=await reader.parameters()
    if [r.kunci for r in rows]!=list(KEYS) or any(r.asal not in ("data","environment") for r in rows):
        raise ValueError("Operational definition changed")
    return {"boleh_ubah":editable,"catatan":("Nilai yang belum pernah disetel dari layar mengikuti environment; yang sudah disetel menang atasnya sampai dikembalikan ke bawaan." if admin else "Hanya Super Admin yang dapat mengubah bagian ini."),"parameter":[dict(kunci=r.kunci,nama=r.nama,satuan=r.satuan,arti=r.arti,
        env=r.env,asal=r.asal,nilai=r.nilai,angka=r.angka if editable else None,
        bawaan=r.bawaan if editable else None,batas=r.batas if editable else None,
        boleh_reset=editable and r.asal=="data") for r in rows]}
