"""Klaim yang disalin dari PadiFlow, dan penjaga baru yang diadu dengan yang lama."""
import pytest
import pytest_asyncio
from sqlalchemy import select, text

from app.timbangan import service
from app.timbangan.klaim.business import pantau, penjaga
from app.timbangan.klaim.business import services as klaim
from app.timbangan.klaim.persistence.models import KlaimTiket, SelisihPenjaga
from app.timbangan.models import TimbanganAkun, TimbanganTransaksi
from tests.pg.test_klaim_tiket import _tiket, _versi, pos  # noqa: F401
from tests.pg.test_produk_terpisah import orang  # noqa: F401

pytestmark = pytest.mark.asyncio

# Hanya kolom yang dibaca. Bentuk sebenarnya milik migrasi PadiFlow.
_TABEL = {
    "kiriman_keluar": "id int primary key, timbangan_transaksi_id int",
    "outgoing_records": "id int primary key, kode varchar(24), status varchar(20), timbangan_transaksi_id int, kiriman_id int",
    "customer_returns": "id int primary key, kode varchar(24), timbangan_transaksi_id int",
    "retur_supplier": "id int primary key, kode varchar(32), status varchar(20), timbangan_transaksi_id int, penerimaan_tiket_id int",
    "finished_goods_stock": "id int primary key, source_type varchar(20), source_id int",
    "byproduct_stock": "id int primary key, source_type varchar(20), source_id int",
    "beras_ke_silo": "id int primary key, source_type varchar(20), source_id int",
    "pengiriman_pk": "id int primary key, status varchar(24)",
    "activity_logs": "id serial primary key, action varchar(10), table_name varchar(64), aksi varchar(64), "
                     "field_name varchar(64), old_value text, new_value text",
}


@pytest_asyncio.fixture
async def pf(mesin, pos):  # noqa: F811
    """Tabel PadiFlow seperlunya. Dibuang lagi supaya uji lain tak ikut melihatnya."""
    dibuat = []
    async with mesin.kw["bind"].begin() as c:
        for nama, kolom in _TABEL.items():
            if await c.scalar(text("SELECT to_regclass(:n)"), {"n": nama}) is None:
                await c.execute(text(f"CREATE TABLE {nama} ({kolom})"))
                dibuat.append(nama)
        for nama in ("purchase_batches", "pk_purchase_batches"):
            await c.execute(text(f"ALTER TABLE {nama} ADD COLUMN IF NOT EXISTS dibatalkan_pada timestamptz, "
                                 "ADD COLUMN IF NOT EXISTS status_batch varchar(20)"))
    pantau.K = pantau.Keadaan()
    yield pos
    async with mesin.kw["bind"].begin() as c:
        for nama in dibuat:
            await c.execute(text(f"DROP TABLE {nama}"))


async def _sql(mesin, *perintah):
    async with mesin() as db:
        for q in perintah:
            await db.execute(text(q))
        await db.commit()


async def _periksa(mesin, tid, *, arsip=False):
    async with mesin() as db:
        assert await pantau.selaraskan(db, arsip=arsip)
        beda = await pantau.periksa(db, tid)
        k = (await db.scalars(select(KlaimTiket).where(KlaimTiket.transaksi_id == tid).order_by(KlaimTiket.kunci))).all()
        trx = await db.get(TimbanganTransaksi, tid)
        baru = penjaga.tertahan(k, perjalanan_pk=bool(trx.pengiriman_pk_id))
        return beda, [(x.pemakai, x.status, x.acuan) for x in k], [t for t, tahan in baru.items() if tahan]


GABAH = "INSERT INTO purchase_batches (id,kode_batch,timbangan_transaksi_id,status_batch) VALUES (1,'GB-1',{t},'baru')"
PK = "INSERT INTO pk_purchase_batches (id,kode_batch,timbangan_transaksi_id,status_batch) VALUES (1,'PK-1',{t},'{s}')"
KELUAR = "INSERT INTO outgoing_records (id,kode,status,timbangan_transaksi_id,kiriman_id) VALUES ({i},'OUT-{i}','{s}',{t},{k})"
RS = "INSERT INTO retur_supplier (id,kode,status,timbangan_transaksi_id,penerimaan_tiket_id) VALUES (1,'RS-1','{s}',{t},{a})"
SEMUA = ["batal", "ubah", "hapus"]


@pytest.mark.parametrize("isi,klaim_nya,tahan", [
    ([], [], []),
    ([GABAH], [("penerimaan", "tercatat", "GB-1")], SEMUA),
    ([PK.replace("{s}", "baru")], [("penerimaan", "tercatat", "PK-1")], SEMUA),
    ([PK.replace("{s}", "ditolak")], [("penolakan", "tercatat", "PK-1")], SEMUA),
    ([KELUAR.format(i=1, s="perintah", t="{t}", k="NULL")], [("pengiriman", "tercatat", "OUT-1")], SEMUA),
    ([KELUAR.format(i=1, s="batal", t="{t}", k="NULL")], [("pengiriman", "dilepas", "OUT-1")], []),
    # Satu truk, dua penerima, satu di antaranya batal: tetap satu klaim.
    (["INSERT INTO kiriman_keluar (id,timbangan_transaksi_id) VALUES (1,{t})",
      KELUAR.format(i=1, s="batal", t="NULL", k=1), KELUAR.format(i=2, s="dimuat", t="NULL", k=1)],
     [("pengiriman", "tercatat", "OUT-1")], SEMUA),
    # Tiket berisi beras dan menir: dua baris stok, satu klaim.
    (["INSERT INTO finished_goods_stock (id,source_type,source_id) VALUES (5,'timbangan',{t})",
      "INSERT INTO byproduct_stock (id,source_type,source_id) VALUES (7,'timbangan',{t})"],
     [("penerimaan", "tercatat", "stok beras #5")], SEMUA),
    ([RS.format(s="diajukan", t="{t}", a="NULL")], [("retur_supplier", "dipegang", "RS-1")], ["ubah", "hapus"]),
    ([RS.format(s="dibatalkan", t="{t}", a="NULL")], [("retur_supplier", "dilepas", "RS-1")], ["hapus"]),
])
async def test_kedua_penjaga_sepakat(mesin, pf, isi, klaim_nya, tahan):
    tid = await _tiket(mesin, pf)
    await _sql(mesin, *(q.replace("{t}", str(tid)) for q in isi))
    beda, k, t = await _periksa(mesin, tid)
    assert (beda, k, t) == ({}, klaim_nya, tahan)


async def test_retur_pelanggan_dan_perjalanan_pk(mesin, pf):
    a, b = await _tiket(mesin, pf), await _tiket(mesin, pf, "W 2 AA")
    await _sql(mesin, f"UPDATE timbangan_transaksi SET arah='RETUR_MASUK' WHERE id={a}",
               f"INSERT INTO customer_returns (id,kode,timbangan_transaksi_id) VALUES (1,'RTR-1',{a})",
               "INSERT INTO pengiriman_pk (id,status) VALUES (9,'dibatalkan')",
               f"UPDATE timbangan_transaksi SET pengiriman_pk_id=9 WHERE id={b}")
    assert await _periksa(mesin, a) == ({}, [("retur_pelanggan", "tercatat", "RTR-1")], SEMUA)
    assert await _periksa(mesin, b) == ({}, [("transfer_pk", "dilepas", "Perjalanan PK #9")], SEMUA)


async def test_produk_yang_stoknya_habis_tetap_memegang_tiket(mesin, pf):
    a, b = await _tiket(mesin, pf), await _tiket(mesin, pf, "W 2 AA")
    async with mesin() as db:
        kode = (await db.get(TimbanganTransaksi, b)).kode
    await _sql(mesin, f"INSERT INTO finished_goods_stock (id,source_type,source_id) VALUES (5,'timbangan',{a})",
               f"INSERT INTO activity_logs (action,table_name,new_value) VALUES ('INSERT','byproduct_stock','{kode} · 100 kg · x')",
               f"INSERT INTO activity_logs (action,table_name,new_value) VALUES ('INSERT','byproduct_stock','{kode}9 · 100 kg · x')")
    assert (await _periksa(mesin, a))[2] == SEMUA
    await _sql(mesin, "DELETE FROM finished_goods_stock WHERE id=5",
               f"INSERT INTO activity_logs (action,table_name,aksi,field_name,old_value) VALUES "
               f"('INSERT','finished_goods_stock','produk_timbang_masuk','timbangan_transaksi_id','{a}')")
    assert await _periksa(mesin, a) == ({}, [("penerimaan", "tercatat", "stok beras #5")], SEMUA)
    assert await _periksa(mesin, b, arsip=True) == ({}, [("penerimaan", "tercatat", "arsip penerimaan produk")], SEMUA)


async def test_dua_beda_yang_disengaja_dikenali(mesin, pf):
    tid = await _tiket(mesin, pf)
    await _sql(mesin, GABAH.format(t=tid))
    await _periksa(mesin, tid)
    await _sql(mesin, "UPDATE purchase_batches SET dibatalkan_pada=now() WHERE id=1")
    beda, k, t = await _periksa(mesin, tid)
    assert beda == {"batal": penjaga.PENERIMAAN_BATAL, "ubah": penjaga.PENERIMAAN_BATAL} and t == ["hapus"]
    assert k == [("penerimaan", "dilepas", "GB-1")]
    # Dicatat ulang: klaim baru hidup, bedanya hilang, riwayatnya tetap ada.
    await _sql(mesin, "INSERT INTO purchase_batches (id,kode_batch,timbangan_transaksi_id,status_batch) "
                      f"VALUES (2,'GB-2',{tid},'baru')")
    beda, k, t = await _periksa(mesin, tid)
    assert (beda, t) == ({}, SEMUA) and [x[1] for x in k] == ["dilepas", "tercatat"]
    async with mesin() as db:
        assert {s.aktif for s in (await db.scalars(select(SelisihPenjaga))).all()} == {False}

    retur = await _tiket(mesin, pf, "W 2 AA")
    await _sql(mesin, RS.format(s="selesai_gudang", t=retur, a="NULL"))
    beda, _, t = await _periksa(mesin, retur)
    assert beda == {"batal": penjaga.RETUR_SELESAI} and t == SEMUA


async def test_tiket_berpindah_dan_pemakaian_ganda(mesin, pf):
    a, b = await _tiket(mesin, pf), await _tiket(mesin, pf, "W 2 AA")
    await _sql(mesin, KELUAR.format(i=1, s="dimuat", t=a, k="NULL"))
    assert (await _periksa(mesin, a))[2] == SEMUA
    await _sql(mesin, f"UPDATE outgoing_records SET timbangan_transaksi_id={b}")
    assert (await _periksa(mesin, a))[::2] == ({}, []) and (await _periksa(mesin, b))[::2] == ({}, SEMUA)
    await _sql(mesin, f"UPDATE outgoing_records SET timbangan_transaksi_id={a}")
    assert (await _periksa(mesin, b))[::2] == ({}, []) and (await _periksa(mesin, a))[::2] == ({}, SEMUA)
    await _sql(mesin, GABAH.format(t=b), PK.format(t=b, s="baru"))
    await _periksa(mesin, b)
    async with mesin() as db:
        s = (await db.scalars(select(SelisihPenjaga).where(SelisihPenjaga.aktif))).all()
        assert [(x.transaksi_id, x.sebab) for x in s] == [(b, penjaga.GANDA)]
        assert "GB-1" in s[0].rincian and "PK-1" in s[0].rincian


async def test_klaim_api_dan_pemantau_tidak_saling_menimpa(mesin, pf):
    a, b = await _tiket(mesin, pf), await _tiket(mesin, pf, "W 2 AA")
    va, vb = await _versi(mesin, a), await _versi(mesin, b)
    async with mesin() as db:
        await klaim.ajukan(db, tid=a, kunci="kiriman-api-1", pemakai="penerimaan", versi=va)
    await _sql(mesin, GABAH.format(t=a), PK.format(t=b, s="baru"))
    beda, k, _ = await _periksa(mesin, a)
    assert beda == {} and k == [("penerimaan", "dipegang", None)]
    await _periksa(mesin, b)
    async with mesin() as db:
        with pytest.raises(klaim.Tolak) as e:
            await klaim.ajukan(db, tid=b, kunci="kiriman-api-2", pemakai="penerimaan", versi=vb)
        assert e.value.kode == "SUDAH_DIPAKAI" and "PK-1" in e.value.pesan
        await db.rollback()
        with pytest.raises(klaim.Tolak) as e:
            await klaim.lepas(db, kunci=f"pantau-pk-1-{b}", alasan="coba")
        assert e.value.kode == "KLAIM_TIDAK_ADA"
        assert (await db.scalars(select(SelisihPenjaga).where(SelisihPenjaga.aktif))).all() == []


async def test_penerimaan_yang_baru_dibatalkan_langsung_bisa_diklaim(mesin, pf):
    tid = await _tiket(mesin, pf)
    await _sql(mesin, GABAH.format(t=tid))
    await _periksa(mesin, tid)
    await _sql(mesin, "UPDATE purchase_batches SET dibatalkan_pada=now()")
    async with mesin() as db:
        r = await klaim.ajukan(db, tid=tid, kunci="kiriman-api-3", pemakai="penerimaan", versi=await _versi(mesin, tid))
    assert r["klaim"]["status"] == "dipegang"


async def test_putaran_menyeluruh_dan_beda_tak_dikenal(mesin, pf, monkeypatch):
    nomor = [await _tiket(mesin, pf, f"W {i} AA") for i in range(1, 5)]
    await _sql(mesin, GABAH.format(t=nomor[0]))
    monkeypatch.setattr(pantau, "SEKALI", 3)
    await pantau.sekali()
    assert pantau.ringkasan() == "putaran=0; selisih=0; dikenal=0; galat=0"
    # Klaim hilang tetapi pemakaiannya ada: penyalinan sendiri memulihkannya.
    await _sql(mesin, "DELETE FROM timbangan_klaim")
    await pantau.sekali()
    assert pantau.ringkasan() == "putaran=1; selisih=0; dikenal=0; galat=0"
    # Penjaga baru yang keliru harus ketahuan, bukan diam.
    monkeypatch.setattr(penjaga, "tertahan", lambda k, **_: dict.fromkeys(SEMUA, False))
    pantau.K.lanjut_pada = 0
    await pantau.sekali()
    await pantau.sekali()
    assert pantau.ringkasan() == "putaran=2; selisih=3; dikenal=0; galat=0"


async def test_penjaga_lama_tetap_yang_menahan(mesin, pf):
    tid = await _tiket(mesin, pf)
    await _sql(mesin, GABAH.format(t=tid))
    async with mesin() as db:
        with pytest.raises(service.LayananError, match="GB-1"):
            await service.void_transaksi(db, akun=await db.get(TimbanganAkun, pf["pid"]),
                                         trx=await db.get(TimbanganTransaksi, tid), alasan="uji")
