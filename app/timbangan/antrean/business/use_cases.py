from .services import Filter, Repository, SesiBerubah, navigasi, lengkapi_nama

async def daftar(repo:Repository, actor, f:Filter, *, scope:str, expected_scope:str|None, activity_labels:dict|None=None):
    if actor is None:raise PermissionError("Sesi diperlukan.")
    f.validasi()
    if expected_scope and expected_scope!=scope:raise SesiBerubah("Sesi berubah. Muat ulang daftar.")
    data,reader,names=await repo.daftar(actor,f)
    data=lengkapi_nama(data,names,activity_labels or {})
    return {"contract":1,"scope":scope,"filter":{"q":f.cari,"batas":f.ukuran},**data},reader

def konteks(actor, *, scope:str, zona:str, versi:str):
    if actor is None:raise PermissionError("Sesi diperlukan.")
    return {"contract":1,"scope":scope,"akun":str(actor.id),"nama":actor.nama,"peran":actor.role_label,"zona":zona,"versi":versi,"navigasi":navigasi(actor)}
