"""Rumus timbang di Rust harus sama persis dengan `logic.hitung`, sampai kalimatnya.

Butuh `TERAFLOW_RUST_BIN` selain `UJI_PG_URL`.
"""
import random
import uuid
from dataclasses import replace
from decimal import Decimal

from sqlalchemy import select

from app.timbangan import hitung_rust, logic, riwayat_rust
from app.timbangan.models import TimbanganAudit, TimbanganTransaksi
from hmu_core import Supplier
from tests.pg.test_bacaan_rust import _masuk, _simpan
from tests.pg.test_rincian_tertaut_rust import _dasar, _selesai, pytestmark, rust  # noqa: F401
from tests.pg.test_produk_terpisah import orang  # noqa: F401

JUTA = float("inf")


def _aturan(acak):
    """Aturan bawaan, dan campuran yang bisa lahir dari master komoditas."""
    asal = acak.choice(logic.JENIS_AWAL)
    if acak.random() < .4:
        return asal
    return replace(asal, acuan=acak.choice([logic.ACUAN_NOTA, logic.ACUAN_SURAT_JALAN, logic.ACUAN_TIDAK_ADA]),
                   ambang_jenis=acak.choice([logic.AMBANG_PER_TON, logic.AMBANG_PER_KARUNG, logic.AMBANG_TETAP, logic.AMBANG_TIDAK_ADA]),
                   ambang_arah=acak.choice([logic.ARAH_SIMETRIS, logic.ARAH_KURANG_SAJA, logic.ARAH_TIDAK_BOLEH_KURANG]),
                   ambang_nilai=acak.choice([0.0, 2.0, 0.05, 0.07, 0.5, 25.0, acak.uniform(0, 30)]),
                   ambang_investigasi_nilai=acak.choice([None, None, 5.0, 0.1, acak.uniform(0, 60)]))


def _kasus(acak):
    bulat = acak.choice([0, 0, 1, 3, 3, 12])
    bruto = round(acak.uniform(1, 21000) if acak.random() < .8 else acak.uniform(1, 600), bulat)
    kosong = None if acak.random() < .3 else round(bruto * acak.uniform(.2, 1.01), bulat)
    netto = bruto - (kosong or 0)
    muatan = [logic.BarisMuatan("X", acak.randint(0, 400), acak.choice([0, .05, .07, .1, .1234, .25, acak.uniform(0, 1)]), 0.0)
              for _ in range(acak.choice([0, 1, 1, 1, 2, 5]))]
    aturan = _aturan(acak)
    if muatan and acak.random() < .85:
        # Didekatkan ke berat barangnya: status dan pembulatannya berubah di sekitar batas.
        barang = netto - sum(m.tara_kg for m in muatan)
        batas = logic._batas(aturan, acuan_kg=barang, jumlah_karung=sum(m.jumlah_karung for m in muatan))
        geser = acak.choice([0, batas, -batas, batas * 2.5, .0005, -.05, acak.uniform(-60, 60)])
        for m in muatan:
            m.berat_acuan_kg = max(0.0, round((barang + geser) / len(muatan), bulat))
    return dict(aturan=aturan, berat_bermuatan_kg=bruto, berat_kosong_kg=kosong, muatan=muatan,
                tara_lain_kg=acak.choice([0, 0, 0, 1.5, round(acak.uniform(0, 50), 3)]), kapasitas_kg=acak.choice([None, 20000, JUTA, 500.5]))


def _satu(**ubah):
    dasar = dict(aturan=logic.JENIS_PETA["GABAH_BASAH"], berat_bermuatan_kg=13600.0, berat_kosong_kg=5000.0,
                 muatan=[logic.BarisMuatan("GABAH_BASAH", 172, .25, 8557.0)], tara_lain_kg=0.0, kapasitas_kg=None)
    return dasar | ubah


async def _sama(daftar):
    dari_rust = []
    for i in range(0, len(daftar), 200):
        bagian = await hitung_rust.hitung_banyak(daftar[i:i + 200])
        assert bagian is not None, "Rust tidak menjawab"
        dari_rust += bagian
    for k, r in zip(daftar, dari_rust, strict=True):
        python = hitung_rust._python(k)
        # repr juga membedakan -0.0 dan bilangan bulat dari pecahan.
        assert repr(r) == repr(python), k
    return dari_rust


async def test_kasus_acak_dan_batas_sama(rust):  # noqa: F811
    acak = random.Random(20261226)
    hasil = await _sama([_kasus(acak) for _ in range(40000)])
    status = [h.status for h in hasil if not isinstance(h, str)]
    # Contohnya memang menyentuh setiap status, bukan kebetulan sama karena semuanya NORMAL.
    assert set(status) == set(logic.STATUS_LABEL) and min(status.count(s) for s in set(status)) > 300
    assert len({h.split("(")[0] for h in hasil if isinstance(h, str)}) >= 3


async def test_penolakan_sama(rust):  # noqa: F811
    m = lambda **k: [replace(logic.BarisMuatan("X", 10, .1, 100.0), **k)]  # noqa: E731
    nan = float("nan")
    hasil = await _sama([
        _satu(berat_bermuatan_kg=nan), _satu(berat_kosong_kg=JUTA), _satu(tara_lain_kg=nan), _satu(tara_lain_kg=-1), _satu(berat_bermuatan_kg=0),
        _satu(muatan=m(tara_per_karung_kg=-.1)), _satu(muatan=m(berat_acuan_kg=nan)), _satu(berat_bermuatan_kg=20000.1), _satu(berat_kosong_kg=0),
        _satu(berat_kosong_kg=13600.0), _satu(muatan=m(jumlah_karung=100000)), _satu(berat_bermuatan_kg=500.6, berat_kosong_kg=None, kapasitas_kg=500.5)])
    assert all(isinstance(h, str) for h in hasil) and len(set(hasil)) == 12


async def test_pratinjau_lewat_rust_dan_cadangannya(mesin, klien, rust):  # noqa: F811
    _masuk(klien, rust)
    tid, = await _simpan(mesin, rust, [_dasar(1, "MASUK", "GABAH_BASAH", supplier_id=rust["sid"])])
    isian = [dict(berat_kg="1000", jumlah_karung="100", berat_acuan_kg="3970"), dict(berat_kg="9000", jumlah_karung="100"), dict(berat_kg="0")]
    jawab = []
    for penghitung in ("laravel-rust", "native"):
        r = [await klien.post(f"/timbangan/tiket/{tid}/pratinjau", data=i) for i in isian]
        assert r[0].headers["x-teraflow-hitung"] == penghitung
        jawab.append([(x.status_code, x.json()) for x in r])
        await riwayat_rust.tutup()
    assert jawab[0] == jawab[1] and [s for s, _ in jawab[0]] == [200, 422, 422]


async def test_tiket_tersimpan_dicocokkan(mesin, rust):  # noqa: F811
    await _simpan(mesin, rust, [_dasar(n, "MASUK", "GABAH_BASAH", supplier_id=rust["sid"], **_selesai(
        berat_bermuatan_kg=Decimal(12000 + n) + Decimal("0.125"))) for n in range(1, 131)])
    await hitung_rust.cocokkan_tiket()
    assert hitung_rust.ringkasan_cocok() == "laravel-rust; tiket=130; beda=0; selesai=1"


async def test_audit_menyebut_penyimpannya(mesin, klien, rust, monkeypatch):  # noqa: F811
    _masuk(klien, rust)
    async with mesin() as db:
        (await db.get(Supplier, rust["sid"])).kledo_contact_id = 77
        await db.commit()

    async def kirim(alamat, **data):
        kunci = str(uuid.uuid4())
        r = await klien.post(f"/timbangan/{alamat}", data=dict(kunci=kunci) | data,
                             headers={"x-timbangan-kiriman": kunci, "x-timbangan-akun": str(rust["pid"])})
        assert r.status_code == 200 and r.json()["tersimpan"], r.text

    for nyala in ("1", "0"):
        for nama in ("SIMPAN_KEDUA", "TIMBANG_PERTAMA_MASUK"):
            monkeypatch.setenv(f"TERAFLOW_RUST_{nama}", nyala)
        await kirim("timbang/GABAH_BASAH", berat_kg="13600", nomor_polisi=f"W 12{nyala} AB", nama_sopir="Budi", supplier_id=rust["sid"])
        async with mesin() as db:
            tid = await db.scalar(select(TimbanganTransaksi.id).order_by(TimbanganTransaksi.id.desc()))
        await kirim(f"tiket/{tid}", berat_kg="5000", jumlah_karung="172", berat_acuan_kg="8557", aksi="selesai")
    async with mesin() as db:
        jejak = (await db.execute(select(TimbanganAudit.aksi, TimbanganAudit.penulis).where(
            TimbanganAudit.entitas == "transaksi").order_by(TimbanganAudit.id))).all()
    monkeypatch.setattr(hitung_rust, "_jalur", (0.0, ""))
    assert [p for _, p in jejak] == ["rust", "rust", "python", "python"], jejak
    assert await hitung_rust.ringkasan_jalur() == "MASUK.SIMPAN_TIMBANG_1=1/2; MASUK.SIMPAN_TIMBANG_2=1/2"
