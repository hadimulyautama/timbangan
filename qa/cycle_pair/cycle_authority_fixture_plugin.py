"""Private tenant setup for the isolated ticket-age test database only."""
import pytest_asyncio
import os
from hmu_core import Perusahaan,ProdukAplikasiPerusahaan,KeanggotaanPerusahaan,AksesProdukAnggota

@pytest_asyncio.fixture(autouse=True)
async def cycle_authority_company(pg,gudang):
    company=int(os.environ["HMU_COMPANY_ID"])
    async with pg() as db:
        db.add(Perusahaan(id=company,kode="UJI-TICKET-AGE",nama="Perusahaan sintetis",aktif=True))
        await db.flush()
        for product in ("padiflow","teraflow"):
            db.add(ProdukAplikasiPerusahaan(company_id=company,produk=product,aktif=True,warisan=False))
        await db.flush()
        for key,role in (("adm","admin"),("op","operator")):
            db.add(KeanggotaanPerusahaan(company_id=company,user_id=gudang[key],peran=role,aktif=True))
        await db.flush()
        for key,role in (("adm","admin"),("op","operator")):
            for product in ("padiflow","teraflow"):
                db.add(AksesProdukAnggota(company_id=company,user_id=gudang[key],produk=product,peran=role,aktif=True))
        await db.commit()
