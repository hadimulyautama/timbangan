"""Retur curah resmi tidak memerlukan karung fiktif untuk timbang kedua."""
import pytest
from app import database
from app.timbangan import service
from app.timbangan.models import TimbanganTransaksi,TimbanganAkun
from test_web import app_uji,klien,login
from test_rincian_supplier import tiket
from klaim_uji import pakai

async def tautan_kg(db,tid,*,curah=True,status='dipegang',supplier=None):
    t=await db.get(TimbanganTransaksi,tid)
    await pakai(db,tid,acuan='RS-UJI',pemakai='retur_supplier',status=status,rincian={'curah':curah,'supplier_id':supplier or t.supplier_id})

async def test_retur_curah_resmi_bisa_selesai_tanpa_karung_fiktif_layanan(klien):
    tid=await tiket(selesai=False)
    async with database.SessionLocal() as db:
        await tautan_kg(db,tid)
        t=await db.get(TimbanganTransaksi,tid);a=await db.get(TimbanganAkun,1)
        t=await service.simpan_timbang_kedua(db,akun=a,kode=t.kode,berat_kg=6570)
        assert t.status_tiket=='SELESAI' and t.jumlah_karung==0 and t.berat_barang_kg==70

async def test_form_pratinjau_dan_post_retur_curah_tidak_meminta_karung(klien):
    tid=await tiket(selesai=False)
    async with database.SessionLocal() as db:await tautan_kg(db,tid)
    await login(klien)
    form=await klien.get(f'/timbangan/tiket/{tid}')
    assert 'name="jumlah_karung"' not in form.text
    r=await klien.post(f'/timbangan/tiket/{tid}/pratinjau',data={'berat_kg':'6570'})
    assert r.status_code==200 and r.json()['tersedia'],r.text
    r=await klien.post(f'/timbangan/tiket/{tid}',data={'berat_kg':'6570','aksi':'selesai'})
    async with database.SessionLocal() as db:
        t=await db.get(TimbanganTransaksi,tid)
        assert t.status_tiket=='SELESAI' and t.jumlah_karung==0,r.text[:400]

@pytest.mark.parametrize('kasus',['kemasan','batal','supplier'])
async def test_pengecualian_curah_hanya_untuk_sumber_resmi_seluruhnya_kg(klien,kasus):
    from app.timbangan.tautan_produksi import retur_supplier_curah
    tid=await tiket(selesai=False)
    async with database.SessionLocal() as db:
        await tautan_kg(db,tid,curah=kasus!='kemasan',status='dilepas' if kasus=='batal' else 'dipegang',supplier=999 if kasus=='supplier' else None)
        t=await db.get(TimbanganTransaksi,tid)
        assert not await retur_supplier_curah(db,t)
        with pytest.raises(service.LayananError,match='Jumlah karung belum diisi'):
            await service.simpan_timbang_kedua(db,akun=await db.get(TimbanganAkun,1),kode=t.kode,berat_kg=6570)
        assert t.status_tiket=='TERBUKA' and t.timbang2_kg is None
