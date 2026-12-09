"""Adapter GET ke pemilik PadiFlow; tidak memakai SQL atau endpoint penulis."""
import json
import asyncio
import httpx
from ..business.status_pengiriman import IdentitasStatus,StatusDilarang,StatusTakTersedia,baca_payload

class StatusPengiriman:
    def __init__(self,client:httpx.AsyncClient,*,token:str,company_id:int,ruang_id:str):
        # URL/client dirakit dari konfigurasi layanan oleh composition root,
        # tidak pernah dari query pengguna. Jangan menyertakan token di log/DTO.
        self._client=client;self._token=token;self._company=company_id;self._ruang=ruang_id

    async def baca(self,tiket_id:int,identitas:IdentitasStatus):
        if type(tiket_id) is not int or not 1<=tiket_id<=2147483647:raise ValueError('Nomor tiket tidak sah')
        if not identitas.sah():raise StatusDilarang('Sesi akun bersama belum tersedia.')
        if not self._token or type(self._company) is not int or self._company<=0 or not self._ruang:raise StatusTakTersedia('Sambungan status belum tersedia.')
        headers={'X-Internal-Token':self._token,'X-HMU-Company':str(self._company),'X-HMU-Ruang':self._ruang,'X-Operator-Akun':str(identitas.akun_bersama_id),'X-Operator-Versi':str(identitas.versi_sesi)}
        if identitas.lihat:headers['X-Produksi-Lihat']=identitas.lihat
        try:
            async with asyncio.timeout(2):
                async with self._client.stream('GET',f'/internal/pengiriman/v1/tiket/{tiket_id}/status',headers=headers,timeout=2,follow_redirects=False) as response:
                    if response.status_code in (401,403):raise StatusDilarang('Akses status PadiFlow ditolak.')
                    if response.status_code!=200:raise StatusTakTersedia('Status PadiFlow belum dapat dibaca.')
                    body=bytearray()
                    async for part in response.aiter_bytes():
                        body.extend(part)
                        if len(body)>1024*1024:raise StatusTakTersedia('Respons status melampaui batas.')
                    return baca_payload(json.loads(body),tiket_id)
        except (TimeoutError,httpx.HTTPError,ValueError,TypeError,KeyError,OverflowError) as exc:
            raise StatusTakTersedia('Status PadiFlow belum dapat dibaca.') from exc

async def baca_terkonfigurasi(tiket_id:int,identitas:IdentitasStatus):
    from app.config import settings
    from hmu_identitas.ruang_data import header_integrasi
    if not settings.produksi_api_url or not settings.produksi_api_token:raise StatusTakTersedia('Sambungan status belum tersedia.')
    try:
        ruang=header_integrasi()
        company=int(ruang['X-HMU-Company'])
        room=ruang['X-HMU-Ruang']
    except (KeyError,ValueError,TypeError) as exc:raise StatusTakTersedia('Ruang status belum tersedia.') from exc
    # Satu GET bounded; tidak mengikuti redirect atau proxy dari lingkungan.
    async with httpx.AsyncClient(base_url=settings.produksi_api_url.rstrip('/'),trust_env=False,timeout=2,follow_redirects=False) as client:
        return await StatusPengiriman(client,token=settings.produksi_api_token,company_id=company,ruang_id=room).baca(tiket_id,identitas)
