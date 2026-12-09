"""Komposisi baca. Status PadiFlow terpisah dari hasil timbang tersimpan."""
from .status_pengiriman import StatusDilarang,StatusTakTersedia
async def baca(ident,actor,repo,provider,identity,policy):
    if identity is None:return {'state':'native','ticket':None},'native',{}
    raw,reader=await repo.baca(ident,actor)
    if raw['state']!='detail':return raw,reader,{}
    names,lock=await repo.metadata()
    raw['ticket']['jenis']=names.get(raw['ticket']['jenis_kode'],raw['ticket']['jenis_kode'])
    permits=policy.permits(raw['ticket'],actor,lock)
    # Repository selesai/ditutup sebelum permintaan HTTP antarproduk.
    try:
        status=await provider(ident,identity)
        raw['ticket']['status_padiflow']={'state':'read','data':status}
    except StatusDilarang:raw['ticket']['status_padiflow']={'state':'forbidden','data':None}
    except StatusTakTersedia:raw['ticket']['status_padiflow']={'state':'unavailable','data':None}
    return raw,reader,permits
