from .services import periksa,periksa_scope

async def baca(repo,actor,f,*,scope,expected=None,daftar=False):
    periksa(actor);f.validasi();periksa_scope(scope,expected)
    if daftar:data,reader=await repo.selisih(f),'native'
    else:data,reader=await repo.ringkasan(actor,f)
    return {'contract':1,'scope':scope,'filter':{'dari':f.dari.isoformat(),'sampai':f.sampai.isoformat()},**data},reader
