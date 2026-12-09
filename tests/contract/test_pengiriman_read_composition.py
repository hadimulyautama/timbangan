from copy import deepcopy
import pytest
from app.timbangan.detail.business.pengiriman_read import baca
from app.timbangan.detail.business.status_pengiriman import IdentitasStatus,StatusDilarang,StatusTakTersedia

@pytest.mark.asyncio
@pytest.mark.parametrize('mode',['ok','denied','timeout','unknown'])
async def test_status_terpisah_dari_timbang_tanpa_fallback_izin(mode):
    steps=[]
    ticket={'id':7,'jenis_kode':'PENGIRIMAN','berat_barang_kg':'4000.125'}
    class Repo:
        async def baca(self,ident,actor):steps.append('local_closed');return {'state':'detail','ticket':deepcopy(ticket)},'laravel-rust'
        async def metadata(self):steps.append('metadata_closed');return {'PENGIRIMAN':'Pengiriman'},22
    class Policy:
        def permits(self,t,a,lock):return {'correct':False,'reason':'Terkunci','other':False}
    async def provider(ident,identity):
        assert steps==['local_closed','metadata_closed'];steps.append('provider')
        if mode=='denied':raise StatusDilarang()
        if mode=='timeout':raise StatusTakTersedia()
        return {'kode':'tidak_pasti' if mode=='unknown' else 'menunggu'}
    raw,reader,permits=await baca(7,object(),Repo(),provider,IdentitasStatus(17,4),Policy())
    assert raw['ticket']['berat_barang_kg']=='4000.125' and ticket=={'id':7,'jenis_kode':'PENGIRIMAN','berat_barang_kg':'4000.125'}
    assert raw['state']=='detail' and reader=='laravel-rust' and not permits['correct']
    status=raw['ticket']['status_padiflow'];assert status['state']=={'denied':'forbidden','timeout':'unavailable'}.get(mode,'read')
    assert status['data'] is None if mode in ('denied','timeout') else status['data']['kode']==('tidak_pasti' if mode=='unknown' else 'menunggu')
    assert steps==['local_closed','metadata_closed','provider']

@pytest.mark.asyncio
async def test_sesi_legacy_tidak_mengarang_kredensial():
    async def never(*args):raise AssertionError('Sesi legacy mencapai jaringan')
    raw,reader,permits=await baca(7,object(),never,never,None,None)
    assert raw=={'state':'native','ticket':None} and reader=='native' and permits=={}
