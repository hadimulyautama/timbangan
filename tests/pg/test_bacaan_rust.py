"""Antrean, Rekap, rincian biasa, dan formulir lanjutan: Rust harus sama dengan Python.

Pengganti penjaga sidik berkas. Penjaga itu mematikan jalur Rust tanpa suara
setiap kali `service.py` berubah; uji ini justru gagal keras bila jawabannya
berbeda atau bila Rust berhenti dipakai. Dibandingkan lewat HTTP, sama seperti
`test_rincian_tertaut_rust.py`. Butuh `TERAFLOW_RUST_BIN` selain `UJI_PG_URL`.
"""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.timbangan import pengiriman, rincian_transfer, riwayat_rust, security, service
from app.timbangan.detail.persistence import dao as rincian
from app.timbangan.models import (
    TimbanganAkun, TimbanganCetak, TimbanganMuatan, TimbanganPemeriksaan, TimbanganPenimbangan, TimbanganTransaksi,
)
from hmu_core import AksesProdukAnggota
from hmu_identitas import peran as P
from hmu_identitas.model import Akun
from hmu_identitas.produk import TERAFLOW
from tests.pg.test_rincian_tertaut_rust import LINTASAN, WAKTU, _dasar, _selesai, pytestmark, rust  # noqa: F401
from tests.pg.test_produk_terpisah import orang  # noqa: F401

API = "/timbangan/api/"
BATAL = dict(status_transaksi="VOID", void_alasan="Salah tiket")
PAKSA = dict(status_tiket="DITUTUP_PAKSA", tutup_paksa_alasan="Truk pulang")
PARTAI = dict(cara_timbang="PARTAI", nomor_polisi=None)


async def _simpan(mesin, o, daftar):
    ids = []
    async with mesin() as db:
        for nilai in daftar:
            lembar = nilai.pop("lembar", ())
            t = TimbanganTransaksi(timbang1_petugas_id=o["pid"], timbang2_petugas_id=o["kedua"] if nilai.get("timbang2_kg") else None, **nilai)
            t.muatan = [TimbanganMuatan(urutan=i + 1, jenis_kode=nilai["jenis_kode"], jumlah_karung=86, tara_per_karung_kg=Decimal("0.1234"),
                                        berat_acuan_kg=Decimal("4290.125"), nomor_acuan=f"DOK-{i}" if i else None, catatan="Basah" if i else None)
                        for i in range(2)]
            if t.cara_timbang == "PARTAI":
                t.penimbangan = [TimbanganPenimbangan(urutan=i, berat_kg=Decimal("50.125") * i, waktu=WAKTU + timedelta(minutes=i),
                                                      catatan="Ulang" if i == 2 else None) for i in (1, 2, 3)]
            db.add(t)
            await db.flush()
            for urutan, oleh in ((1, o["pid"]), (2, o["kedua"])):
                db.add(TimbanganCetak(transaksi_id=t.id, urutan=urutan, format="A5", ulang=urutan > 1, revisi=0,
                                      alasan="Kertas macet" if urutan > 1 else None, waktu=WAKTU, oleh_id=oleh))
            for status in lembar:
                db.add(TimbanganPemeriksaan(transaksi_id=t.id, status=status, kategori_hasil="SELISIH_WAJAR", catatan_resolusi="Karung basah",
                                            ditutup_pada=WAKTU if status == "SELESAI" else None, dilaporkan_ke="Pak Uji"))
            ids.append(t.id)
        await db.commit()
    return ids


async def _bandingkan(klien, monkeypatch, sakelar, kepala, alamat, **params):
    """Alamat yang sama dibaca dua kali; hanya sakelar pembacanya yang berbeda."""
    hasil = []
    for nyala in ("0", "1"):
        monkeypatch.setenv(sakelar, nyala)
        r = await klien.get(API + alamat, params=params)
        assert r.status_code == 200, (alamat, params, r.text)
        isi = r.json()
        for bagian in (isi, isi.get("formulir") or {}):
            bagian.pop("kunci", None)  # kunci pencegah kiriman ganda dan jam formulir memang baru setiap kali dibuka
            (bagian.get("values") or {}).pop("waktu", None)
        hasil.append((r.headers[f"x-teraflow-{kepala}-reader"], isi))
    (python, a), (dari_rust, b) = hasil
    assert a == b, (alamat, params)
    assert python == "native", (alamat, params)
    return dari_rust, b


async def _jadikan_admin(mesin, o):
    """Peran di perusahaan disamakan dengan profil lokal; bila berbeda, formulir dan Transfer memakai Python."""
    async with mesin() as db:
        (await db.get(AksesProdukAnggota, (o["cid"], o["uid"], TERAFLOW))).peran = P.ADMIN
        await db.commit()


def _masuk(klien, o):
    klien.cookies.set(security.NAMA_COOKIE, security.buat_token(o["pid"]))


async def test_antrean_partai_dan_truk(mesin, klien, rust, monkeypatch):  # noqa: F811
    _masuk(klien, rust)
    s, p = rust["sid"], rust["plid"]
    # Waktu kembar sengaja ada: urutannya harus tetap memakai nomor tiket.
    daftar = [_dasar(n, "MASUK", "GABAH_BASAH", supplier_id=s, timbang1_waktu=WAKTU + timedelta(minutes=n % 3), **PARTAI) for n in range(1, 8)]
    daftar += [_dasar(8, "BEBAS", "BEBAS", pihak_nama="Orang lewat", timbang1_waktu=None, **PARTAI),
               _dasar(9, "MASUK", "GABAH_BASAH", jasa=True, pelanggan_id=p, timbang1_waktu=None, timbang1_waktu_sistem=None, **PARTAI),
               _dasar(10, "MASUK", "GABAH_BASAH", supplier_id=s, **PARTAI, **_selesai()), _dasar(11, "MASUK", "GABAH_BASAH", **PARTAI, **BATAL),
               _dasar(12, "MASUK", "GABAH_BASAH", supplier_id=s, timbang1_waktu_sistem=None), _dasar(13, "BEBAS", "BEBAS", pihak_nama=""),
               _dasar(14, "RETUR_KELUAR", "RETUR_SUPPLIER", supplier_id=s), _dasar(15, "RETUR_MASUK", "RETUR_PELANGGAN", pelanggan_id=p),
               _dasar(16, "MASUK", "GABAH_BASAH", supplier_id=s, **PAKSA)]
    await _simpan(mesin, rust, daftar)
    for tab, jumlah in (("partai", 9), ("truk", 4)):
        for halaman in (1, 2, 3, 99):
            pembaca, isi = await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_ANTREAN", "antrean", f"v1/antrean/{tab}", halaman=halaman, batas=20)
            assert (pembaca, isi["total"], len(isi["baris"])) == ("laravel-rust", jumlah, jumlah)
    # Lebih dari satu halaman.
    await _simpan(mesin, rust, [_dasar(100 + n, "MASUK", "GABAH_BASAH", supplier_id=s, **(PARTAI if n % 2 else {})) for n in range(60)])
    for tab in ("partai", "truk"):
        for halaman in (1, 2, 3):
            assert (await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_ANTREAN", "antrean", f"v1/antrean/{tab}", halaman=halaman, batas=20))[0] == "laravel-rust"
    # Pencarian dan truk Pengiriman tetap memakai pembaca lengkap.
    assert (await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_ANTREAN", "antrean", "v1/antrean/truk", q="UJI-01"))[0] == "native"
    await _simpan(mesin, rust, [_dasar(200, "KELUAR", "PENGIRIMAN", pelanggan_id=p)])
    assert (await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_ANTREAN", "antrean", "v1/antrean/truk"))[0] == "native"


async def test_rekap(mesin, klien, rust, monkeypatch):  # noqa: F811
    await _jadikan_admin(mesin, rust)
    _masuk(klien, rust)
    s, p = rust["sid"], rust["plid"]
    hari = lambda n: dict(tanggal=date(2026, 12, n))  # noqa: E731
    daftar = [_dasar(1, "MASUK", "GABAH_BASAH", supplier_id=s, **_selesai(**hari(18), status_kontrol="KURANG"), lembar=["DIBUKA"]),
              _dasar(2, "KELUAR", "PENGIRIMAN", pelanggan_id=p, **_selesai(berat_barang_kg=Decimal("4000.333"))),
              _dasar(3, "RETUR_MASUK", "RETUR_PELANGGAN", pelanggan_id=p, **_selesai()),
              _dasar(4, "RETUR_KELUAR", "RETUR_SUPPLIER", supplier_id=s, **_selesai(selisih_kg=None, status_kontrol="KELEBIHAN"), lembar=["SELESAI"]),
              _dasar(5, "BEBAS", "BEBAS", **_selesai(status_kontrol="TANPA_KONTROL")), _dasar(6, "TRANSFER", "TRANSFER", **_selesai()),
              _dasar(7, "MASUK", "GABAH_BASAH", supplier_id=s, **_selesai(**BATAL), lembar=["DIBUKA"]), _dasar(8, "MASUK", "GABAH_BASAH", **PAKSA),
              _dasar(9, "MASUK", "GABAH_BASAH", supplier_id=s, **hari(21))]
    await _simpan(mesin, rust, daftar)
    for dari, sampai in (("2026-12-20", "2026-12-20"), ("2026-12-18", "2026-12-21"), ("2026-01-01", "2026-12-31"), ("2025-01-01", "2025-01-02")):
        pembaca, isi = await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_REKAP", "rekap", "v1/rekap", dari=dari, sampai=sampai)
        assert pembaca == "laravel-rust"
    assert isi["ringkasan"]["jumlah"] == 0 and isi["ringkasan"]["pemeriksaan_terbuka"] == 2


async def test_rincian_partai_dan_timbang_bebas(mesin, klien, rust, monkeypatch):  # noqa: F811
    _masuk(klien, rust)
    s, p = rust["sid"], rust["plid"]
    m, b = ("MASUK", "GABAH_BASAH"), ("BEBAS", "BEBAS")
    # (isi, versi terendah yang menampilkannya; 9 = tetap halaman lengkap)
    kasus = [(_dasar(1, *m, supplier_id=s, **PARTAI), 1), (_dasar(2, *m, supplier_id=s, **PARTAI, **_selesai(jumlah_revisi=2)), 1),
             (_dasar(3, *m, jasa=True, pelanggan_id=p, **PARTAI, **_selesai(**BATAL)), 1), (_dasar(4, *b, pihak_nama="Orang lewat", **PARTAI, **PAKSA), 1),
             (_dasar(5, *b), 2), (_dasar(6, *b, pihak_nama="Orang lewat", **_selesai()), 2),
             (_dasar(7, *b, **_selesai(cara_timbang="SEKALI", berat_kosong_kg=None, timbang2_kg=None, timbang2_waktu=None)) | {"cara_timbang": "SEKALI"}, 2),
             (_dasar(8, *b, **_selesai(), lembar=["SELESAI"]), 3), (_dasar(9, *b, **_selesai(), lembar=["DIBUKA"]), 9),
             (_dasar(10, *b, **_selesai(), lembar=["SELESAI", "SELESAI"]), 9), (_dasar(11, *m, supplier_id=s, **PARTAI, **_selesai(), lembar=["SELESAI"]), 9),
             (_dasar(12, *m, supplier_id=s), 9), (_dasar(13, "KELUAR", "PENGIRIMAN", pelanggan_id=p), 9)]
    ids = await _simpan(mesin, rust, [k for k, _ in kasus])
    for versi in (1, 2, 3):
        for tid, (_, mulai) in zip(ids, kasus):
            pembaca, isi = await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_DETAIL", "detail", f"v{versi}/detail", id=tid)
            assert (pembaca, isi["state"]) == ("laravel-rust", "detail" if versi >= mulai else "native"), (versi, tid)
    await riwayat_rust.tutup()
    monkeypatch.setenv("TERAFLOW_RUST_DETAIL", "1")
    r = await klien.get(API + "v3/detail", params={"id": ids[1]})
    assert (r.headers["x-teraflow-detail-reader"], r.json()["state"]) == ("native", "detail")


async def test_rincian_pengiriman_dan_transfer(mesin, klien, rust, monkeypatch):  # noqa: F811
    """Tidak ada pembaca Python yang setara; acuannya isi tersimpan pada tiket."""
    for nama in ("REACT", "RUST"):
        monkeypatch.setenv(f"TERAFLOW_{nama}_DETAIL_TRANSFER", "1")
    await _jadikan_admin(mesin, rust)
    p = rust["plid"]
    baris = lambda n, **k: dict(jenis_kode="BERAS", nama="Beras", jumlah_karung=86, berat_kg="4290.125", tara_per_karung_kg="0.12",  # noqa: E731
                                satuan="karung", perintah_id=n, kode_perintah=f"DO-{n}", outgoing_item_id=n) | k
    bersama = pengiriman.cuplikan(dict(kiriman_id=9, kode_perintah="KR-9", sidik_sumber="s" * 8, penerima=[
        dict(perintah_id=n, kode_perintah=f"DO-{n}", pelanggan_id=n, pelanggan=f"Toko {n}") for n in (1, 2)],
        muatan=[baris(1, pelanggan_id=1, pelanggan="Toko 1"), baris(2, pelanggan_id=2, pelanggan="Toko 2")]))
    lama = pengiriman.cuplikan(dict(pelanggan="Toko lama", muatan=[baris(4), baris(5)]))
    k = ("KELUAR", "PENGIRIMAN")
    t = ("TRANSFER", "TRANSFER")
    ids = await _simpan(mesin, rust, [
        _dasar(1, *k, pelanggan_id=p, pengiriman_snapshot=bersama, **_selesai()), _dasar(2, *k, pelanggan_id=p, pengiriman_snapshot=lama, **_selesai()),
        _dasar(3, *k, pelanggan_id=p, **_selesai()), _dasar(4, *k, pelanggan_id=p, pengiriman_snapshot=bersama),
        _dasar(5, *t, lintasan_transfer=LINTASAN), _dasar(6, *t, lintasan_transfer=LINTASAN, **_selesai()),
        _dasar(7, *t, pihak_nama="Gudang 1 ke Gudang 2", **_selesai(**BATAL)), _dasar(8, *t, pengiriman_pk_id=4, **_selesai())])
    async with mesin() as db:
        akun = Akun(username="uji", status="aktif", password_hash="x", token_version=1, user_id=rust["uid"])
        db.add(akun)
        await db.flush()
        (await db.get(TimbanganAkun, rust["pid"])).akun_id = akun.id
        await db.commit()
    klien.cookies.set(security.NAMA_COOKIE, security.buat_token_bersama(akun.id, versi=1))
    keadaan = []
    for tid in ids:
        jenis = "pengiriman" if tid in ids[:4] else "transfer"
        r = await klien.get(f"{API}v1/detail-{jenis}", params={"id": tid})
        isi = r.json()
        keadaan.append((r.headers["x-teraflow-detail-reader"], isi["state"]))
        if isi["state"] != "detail":
            continue
        async with mesin() as db:
            b = await service.ambil_transaksi(db, tid)
            cetak = list(await db.scalars(select(TimbanganCetak).where(TimbanganCetak.transaksi_id == tid).order_by(TimbanganCetak.urutan)))
            harap = rincian.serialize(b.trx, None, cetak)
            harap.pop("pihak")  # kedua layar memakai daftar penerima atau lintasan di bawah
            assert {n: isi["ticket"][n] for n in harap} == harap, tid
            if jenis == "transfer":
                server, layar = await rincian_transfer.baca(db, b.trx, None, cetak), isi["ticket"]["transfer"]
                assert (layar["lintasan"], layar["terstruktur"], layar["karung"]) == (server["lintasan"], server["terstruktur"], server["karung"])
                assert (layar["kemasan"] and Decimal(layar["kemasan"])) == server["kemasan"]
                assert layar["petugas1"] == server["orang"][rust["pid"]]
            else:
                assert sum(len(g["baris"]) for g in isi["ticket"]["pengiriman"]["kelompok"]) == 2
    rinci, penuh = ("laravel-rust", "detail"), ("laravel-rust", "native")
    assert keadaan == [rinci, rinci, penuh, penuh, rinci, rinci, rinci, penuh]


async def test_formulir_lanjut_partai_dan_timbang_kedua(mesin, klien, rust, monkeypatch, tmp_path):  # noqa: F811
    from app.timbangan.timbang_kedua.presentation import controllers
    (tmp_path / "index.html").write_text("uji")
    monkeypatch.setattr(controllers, "DIST", tmp_path)
    for nama in ("REACT_TIMBANG_KEDUA", *(f"{a}_TIMBANG_KEDUA_{b}" for a in ("REACT", "RUST") for b in ("JASA", "BEBAS"))):
        monkeypatch.setenv("TERAFLOW_" + nama, "1")
    await _jadikan_admin(mesin, rust)
    _masuk(klien, rust)
    s, p = rust["sid"], rust["plid"]
    m = ("MASUK", "GABAH_BASAH")
    ids = await _simpan(mesin, rust, [
        _dasar(1, *m, supplier_id=s, **PARTAI), _dasar(2, *m, supplier_id=s, **PARTAI, **_selesai()), _dasar(3, *m, jasa=True, pelanggan_id=p, **PARTAI),
        _dasar(4, *m, supplier_id=s), _dasar(5, *m, jasa=True, pelanggan_id=p), _dasar(6, "BEBAS", "BEBAS", pihak_nama="Orang lewat")])
    for tid in ids[:3]:
        assert (await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_PARTAI_FORM", "form", f"v1/partai-form/lanjut/{tid}"))[0] == "laravel-rust-partai/native-policy"
    for tid in ids[3:]:
        assert (await _bandingkan(klien, monkeypatch, "TERAFLOW_RUST_TIMBANG_KEDUA", "form", f"v1/timbang-kedua/{tid}"))[0] == "laravel-rust-second/native-policy"
