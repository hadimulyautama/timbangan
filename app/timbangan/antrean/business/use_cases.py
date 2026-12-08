from .services import Filter, Repository, SesiBerubah

async def daftar(repo:Repository, actor, f:Filter, *, scope:str, expected_scope:str|None):
    if actor is None:raise PermissionError("Sesi diperlukan.")
    f.validasi()
    if expected_scope and expected_scope!=scope:raise SesiBerubah("Sesi berubah. Muat ulang daftar.")
    data,reader=await repo.daftar(actor,f)
    return {"contract":1,"scope":scope,"filter":{"q":f.cari,"batas":f.ukuran},**data},reader

def konteks(actor, *, scope:str, nav:list[dict], zona:str, versi:str):
    if actor is None:raise PermissionError("Sesi diperlukan.")
    return {"contract":1,"scope":scope,"nama":actor.nama,"peran":actor.role_label,"zona":zona,"versi":versi,"navigasi":nav}
