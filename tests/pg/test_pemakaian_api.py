"""PadiFlow melaporkan pemakaian tiket; penjaga TeraFlow memakainya."""
import pytest
from sqlalchemy import select, text

from app.timbangan import service, tautan_produksi
from app.timbangan.klaim.business import services as klaim
from app.timbangan.klaim.persistence.models import KlaimTiket
from app.timbangan.models import TimbanganAkun, TimbanganAudit, TimbanganTransaksi
from hmu_core import Pelanggan
from tests.pg.test_klaim_tiket import _ajukan, _tiket, _versi, pos  # noqa: F401
from tests.pg.test_produk_terpisah import orang  # noqa: F401

pytestmark = pytest.mark.asyncio


def baris(tid, keadaan="tercatat", pemakai="penerimaan", kunci=None, **lain):
    return {"kunci": kunci or f"kunci-api-{tid}", "tiket_id": tid, "pemakai": pemakai, "keadaan": keadaan, **lain}


async def lapor(mesin, *b, hidup=None):
    async with mesin() as db:
        r = await klaim.laporkan(db, baris=list(b), hidup=hidup)
        return list(r["hasil"].values()), r.get("cocok")


async def aktifkan(mesin, *b):
    hidup = sum(x["keadaan"] != "dilepas" for x in b)
    assert await lapor(mesin, *b, hidup=hidup) == (["ok"] * len(b), True)


async def coba(mesin, tid, *, hapus=False):
    """→ None bila boleh, atau pesan penolakannya. Tidak menyimpan."""
    async with mesin() as db:
        trx = await db.get(TimbanganTransaksi, tid)
        try:
            if hapus:
                await tautan_produksi.pastikan_retur_supplier(db, trx, tindakan="Menghapus", termasuk_riwayat=True)
            await tautan_produksi.pastikan_bebas_tautan(db, trx, tindakan="Membatalkan")
        except service.LayananError as e:
            return str(e)
        finally:
            await db.rollback()


async def test_penerimaan_batal_membebaskan_tiket_tetapi_tidak_boleh_dihapus(mesin, pos):  # noqa: F811
    tid = await _tiket(mesin, pos)
    # Laporan yang belum lengkap pun sudah menahan tiketnya.
    assert await lapor(mesin, baris(tid, acuan="GB-API"), hidup=2) == (["ok"], False)
    assert "GB-API" in await coba(mesin, tid)
    await aktifkan(mesin, baris(tid, acuan="GB-API"))
    assert "GB-API" in await coba(mesin, tid)
    # Penerimaan dibatalkan di PadiFlow, baris batch-nya tetap ada.
    assert await lapor(mesin, baris(tid, "dilepas", alasan="dibatalkan")) == (["ok"], None)
    assert await coba(mesin, tid) is None
    assert "penerimaan" in await coba(mesin, tid, hapus=True)
    async with mesin() as db:
        trx = await db.get(TimbanganTransaksi, tid)
        await service.void_transaksi(db, akun=await db.get(TimbanganAkun, pos["pid"]), trx=trx, alasan="salah truk")
    with pytest.raises(klaim.Tolak, match="dibatalkan"):
        await _ajukan(mesin, tid, await _versi(mesin, tid))


async def test_retur_supplier_ditahan_begitu_barangnya_keluar(mesin, pos):  # noqa: F811
    tid = await _tiket(mesin, pos)
    b = baris(tid, "dipegang", "retur_supplier", acuan="RS-1", rincian={"curah": True, "supplier_id": 5})
    await aktifkan(mesin, b)
    assert await coba(mesin, tid) is None  # stok belum bergerak
    assert "Retur ke Supplier" in await coba(mesin, tid, hapus=True)
    async with mesin() as db:
        trx = await db.get(TimbanganTransaksi, tid)
        db.autoflush = False  # supplier 5 tak pernah ada di sini
        trx.arah, trx.jenis_kode, trx.supplier_id = "RETUR_KELUAR", "RETUR_SUPPLIER", 5
        assert await tautan_produksi.retur_supplier_curah(db, trx)
        trx.supplier_id = 6
        assert not await tautan_produksi.retur_supplier_curah(db, trx)
        await db.rollback()
    assert (await lapor(mesin, {**b, "keadaan": "tercatat"}))[0] == ["ok"]
    assert "RS-1" in await coba(mesin, tid)


async def test_laporan_aman_diulang_dan_menolak_pemakai_kedua(mesin, pos):  # noqa: F811
    a, b = await _tiket(mesin, pos), await _tiket(mesin, pos, "W 2 AA")
    assert await lapor(mesin, baris(a, acuan="GB-1"), hidup=2) == (["ok"], False)
    assert await lapor(mesin, baris(a, acuan="GB-1"), baris(a, kunci="kunci-lain-1"), baris(b, kunci=f"kunci-api-{a}"),
                       baris(999999)) == (["bentrok", "bentrok", "tiket_tidak_ada"], None)
    async with mesin() as db:
        k = (await db.scalars(select(KlaimTiket))).all()
        assert [(x.transaksi_id, x.status, x.acuan) for x in k] == [(a, "tercatat", "GB-1")]
        assert (await klaim.sambungan(db))["penjaga"] == "belum-lengkap"
        assert len((await klaim.sambungan(db))["basis"]) == 12


async def test_pk_ditolak_menutup_tiket_dan_pelanggan_mengikuti_pengiriman(mesin, pos):  # noqa: F811
    a, b = await _tiket(mesin, pos), await _tiket(mesin, pos, "W 2 AA")
    async with mesin() as db:
        p = Pelanggan(nama_pelanggan="Toko Uji")
        db.add(p)
        await db.commit()
        pid = p.id
    async with mesin() as db:
        await db.execute(text("UPDATE timbangan_transaksi SET arah='KELUAR', supplier_id=NULL, pihak_nama=NULL WHERE id=:b"), {"b": b})
        await db.commit()
    tolak = baris(a, pemakai="penolakan", acuan="PK-1", rincian={"tutup_paksa": "PK ditolak di produksi: basah"},
                  pelaku={"id": pos["uid"], "nama": "Bu Uji"})
    kirim = baris(b, pemakai="pengiriman", acuan="OUT-1", rincian={"pelanggan_id": pid, "pelanggan": "Toko Uji"})
    tanpa = {**kirim, "rincian": {"pelanggan_id": 987654, "pelanggan": "Belum tersalin"}}
    assert (await lapor(mesin, tolak, tanpa))[0] == ["ok", "sibuk"]
    assert (await lapor(mesin, tolak, kirim))[0] == ["ok", "ok"]
    async with mesin() as db:
        ta, tb = await db.get(TimbanganTransaksi, a), await db.get(TimbanganTransaksi, b)
        assert (ta.status_tiket, ta.tutup_paksa_alasan) == ("DITUTUP_PAKSA", "PK ditolak di produksi: basah")
        assert (tb.pelanggan_id, tb.pihak_nama) == (pid, "Toko Uji")
        jejak = (await db.scalars(select(TimbanganAudit).where(TimbanganAudit.aksi.in_(("TUTUP_PAKSA", "KOREKSI_PIHAK")))
                                  .order_by(TimbanganAudit.id))).all()
        assert [(j.entitas_id, j.akun_nama) for j in jejak] == [(ta.kode, "Bu Uji"), (tb.kode, "PadiFlow")]


async def test_produk_yang_sudah_jadi_stok(mesin, pos):  # noqa: F811
    tid = await _tiket(mesin, pos)
    await aktifkan(mesin, baris(tid, acuan="stok beras #5", rincian={"produk": True}))
    async with mesin() as db:
        assert await tautan_produksi.produk_tertaut(db, await db.get(TimbanganTransaksi, tid)) == ["stok beras #5"]
