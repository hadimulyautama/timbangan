"""Kontrak konsumen; tidak memakai credential atau jaringan produksi."""
from datetime import datetime,timezone
import httpx,pytest
from app.timbangan.detail.business.status_pengiriman import IdentitasStatus,StatusTakTersedia,StatusDilarang
from app.timbangan.detail.persistence.pengiriman_api import StatusPengiriman

def payload(kode='menunggu'):
    return dict(contract=1,tiket_id=7,kode=kode,alasan='tautan_ambigu' if kode=='tidak_pasti' else None,perintah=[] if kode in ('belum','tidak_pasti') else [dict(id=1,kode='SINTETIS',status='dimuat' if kode=='menunggu' else 'selesai',href='/barang-keluar/1')],checked_at=datetime.now(timezone.utc).isoformat())

@pytest.mark.asyncio
@pytest.mark.parametrize('kode',['belum','menunggu','terverifikasi','tidak_pasti'])
async def test_kode_pemilik_tetap_berbeda(kode):
    def handle(req):
        assert req.method=='GET' and req.url.path=='/internal/pengiriman/v1/tiket/7/status'
        assert req.headers['x-operator-akun']=='17' and req.headers['x-operator-versi']=='4'
        assert req.headers['x-hmu-company']=='41' and req.headers['x-hmu-ruang']=='fixture41'
        return httpx.Response(200,json=payload(kode))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle),base_url='http://fixture',trust_env=False) as c:
        data=await StatusPengiriman(c,token='fixture',company_id=41,ruang_id='fixture41').baca(7,IdentitasStatus(17,4))
    assert data['kode']==kode

@pytest.mark.asyncio
@pytest.mark.parametrize('mode',['forbidden','timeout','unavailable','redirect','invalid','oversize','wrong_ticket','external_href'])
async def test_gagal_tidak_menjadi_belum(mode):
    calls=[]
    def handle(req):
        calls.append(req)
        if mode=='timeout':raise httpx.ReadTimeout('sintetis',request=req)
        if mode=='forbidden':return httpx.Response(403,json={'code':'FORBIDDEN'})
        if mode=='unavailable':return httpx.Response(503,json={'code':'READ_UNAVAILABLE'})
        if mode=='redirect':return httpx.Response(307,headers={'Location':'http://other-fixture/status'})
        if mode=='invalid':return httpx.Response(200,json={'kode':'belum'})
        if mode=='oversize':return httpx.Response(200,content=b'x'*(1024*1024+1))
        j=payload()
        if mode=='wrong_ticket':j['tiket_id']=8
        if mode=='external_href':j['perintah'][0]['href']='https://other-fixture/status'
        return httpx.Response(200,json=j)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle),base_url='http://fixture',trust_env=False) as c:
        with pytest.raises(StatusDilarang if mode=='forbidden' else StatusTakTersedia):await StatusPengiriman(c,token='fixture',company_id=41,ruang_id='fixture41').baca(7,IdentitasStatus(17,4))
    assert len(calls)==1

@pytest.mark.asyncio
async def test_retry_baca_ulang_tanpa_cache():
    calls=[]
    def handle(req):
        calls.append(req)
        return httpx.Response(503 if len(calls)==1 else 200,json={'code':'READ_UNAVAILABLE'} if len(calls)==1 else payload('terverifikasi'))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle),base_url='http://fixture',trust_env=False) as c:
        repo=StatusPengiriman(c,token='fixture',company_id=41,ruang_id='fixture41')
        with pytest.raises(StatusTakTersedia):await repo.baca(7,IdentitasStatus(17,4))
        assert (await repo.baca(7,IdentitasStatus(17,4)))['kode']=='terverifikasi'
    assert len(calls)==2

@pytest.mark.parametrize('kind',['shared','legacy','unlinked','different','tampered'])
def test_identitas_tidak_memakai_id_profil_atau_versi_buatan(monkeypatch,kind):
    from types import SimpleNamespace
    from fastapi import Request
    from app.timbangan import security
    from app.timbangan.detail.presentation.status_identity import dari_sesi
    monkeypatch.setattr(security,'_kunci',lambda:b'fixture-status-session-key-0123456789')
    token=security.buat_token_bersama(17,versi=4) if kind!='legacy' else security.buat_token(903,versi=99)
    if kind=='tampered':token+='rusak'
    request=Request({'type':'http','headers':[(b'cookie',(security.NAMA_COOKIE+'='+token).encode())]})
    profile=SimpleNamespace(id=903,akun_id=None if kind=='unlinked' else 18 if kind=='different' else 17,token_version=99)
    value=dari_sesi(request,profile)
    if kind=='shared':assert value==IdentitasStatus(17,4)
    else:assert value is None


@pytest.mark.asyncio
async def test_absolute_deadline_bounds_trickling_body_without_implicit_retry():
    import asyncio,time
    calls=[]
    class Trickle(httpx.AsyncByteStream):
        async def __aiter__(self):
            for _ in range(5):
                await asyncio.sleep(.65)
                yield b' '
    def handle(request):
        calls.append(request)
        return httpx.Response(200,stream=Trickle())
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle),base_url='http://fixture',trust_env=False) as c:
        repo=StatusPengiriman(c,token='fixture',company_id=41,ruang_id='fixture41')
        start=time.monotonic()
        with pytest.raises(StatusTakTersedia):await repo.baca(7,IdentitasStatus(17,4))
        assert 1.8<time.monotonic()-start<2.8
    assert len(calls)==1
