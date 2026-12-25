"""TeraFlow di basis data sendiri: salinan PadiFlow dan perintah akun."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.timbangan.salinan import inti, services
from app.timbangan.salinan.aturan import AWALAN, KIRIM, SUMBER, TERIMA
from tests.pg.test_klaim_tiket import _tiket, pos  # noqa: F401
from tests.pg.test_produk_terpisah import orang  # noqa: F401

pytestmark = pytest.mark.asyncio


def halaman(*baris, lanjut=False):
    """Jawaban PadiFlow yang basis datanya lain, untuk satu supplier per baris."""
    async def ambil(sesudah):
        isi = [] if sesudah[0] >= 90 else list(baris)
        return {"kontrak": 1, "basis": "lain-padiflo", "aman": 90, "akhir": [80, "suppliers", "{}"], "lanjut": lanjut,
                "tabel": {"suppliers": {"kolom": ["id", "nama_supplier", "status"], "baris": isi}}}
    return ambil


async def satu(mesin, sql, **isi):
    async with mesin() as db:
        r = await db.execute(text(sql), isi)
        await db.commit()
        return r.scalar() if r.returns_rows else r.rowcount


async def test_salinan_menambah_mengubah_menghapus_dan_galat_menahan_kursor(mesin):
    async def tarik(*b):
        return await inti.tarik(mesin, AWALAN, SUMBER, TERIMA, halaman(*b))

    nama = "SELECT nama_supplier FROM suppliers WHERE id = 71"
    assert await tarik([10, '{"id": 71}', '{"id": 71, "nama_supplier": "Lama", "status": "aktif"}'])
    assert await satu(mesin, nama) == "Lama"
    await satu(mesin, f"UPDATE {AWALAN}salinan_sumber SET kursor = '[0, \"\", \"{{}}\"]'")
    # Baris rusak tidak menahan yang lain, tetapi kursornya berhenti di sana.
    assert await tarik([20, '{"id": 72}', '{"id": 72, "nama_supplier": null, "status": "aktif"}'],
                       [30, '{"id": 71}', '{"id": 71, "nama_supplier": "Baru", "status": "aktif"}'])
    assert await satu(mesin, nama) == "Baru"
    assert await satu(mesin, f"SELECT kursor->>0 FROM {AWALAN}salinan_sumber") == "20"
    async with mesin() as db:
        assert "galat=1" in await inti.keadaan(db, AWALAN, SUMBER)
    assert await tarik([40, '{"id": 71}', None])
    assert await satu(mesin, nama) is None


async def test_satu_basis_tidak_menyalin_dan_perubahan_tiket_tercatat(mesin, pos):  # noqa: F811
    async with mesin() as db:
        # Basis data uji dibuat dari model, jadi pemicunya dipasang di sini.
        await db.execute(text(inti.sql_fungsi(AWALAN, "public")))
        for nama in ("timbangan_transaksi", "timbangan_akun"):
            for sql in inti.sql_pasang(AWALAN, KIRIM[nama]):
                await db.execute(text(sql))
        await db.commit()
        sidik = await inti.basis(db)

    async def sama(sesudah):
        return {"kontrak": 1, "basis": sidik, "aman": 1, "akhir": sesudah, "lanjut": False, "tabel": {}}

    assert await inti.tarik(mesin, AWALAN, SUMBER, TERIMA, sama) is False
    tid = await _tiket(mesin, pos)
    async with mesin() as db:
        isi = await inti.perubahan(db, AWALAN, KIRIM, inti.AWAL)
    assert isi["basis"] == sidik
    assert [b[1] for b in isi["tabel"]["timbangan_transaksi"]["baris"]] == [f'{{"id": {tid}}}']
    assert "password_hash" not in isi["tabel"]["timbangan_akun"]["kolom"]


async def test_salinan_yang_dipagari_hanya_bisa_ditulis_penyalin(mesin):
    async with mesin() as db:
        await db.execute(text(inti.sql_pagar(AWALAN, "PadiFlow", "public")))
        await db.execute(text(inti.sql_pasang_pagar(AWALAN, "suppliers")))
        with pytest.raises(DBAPIError, match="salinan milik PadiFlow"):
            async with db.begin_nested():
                await db.execute(text("INSERT INTO suppliers (nama_supplier, status) VALUES ('X', 'aktif')"))
        galat = await inti.terapkan(db, TERIMA, {"suppliers": {"kolom": ["id", "nama_supplier", "status"], "baris": [
            [1, '{"id": 73}', '{"id": 73, "nama_supplier": "Lewat salinan", "status": "aktif"}']]}})
        assert galat == (None, None)
        await db.rollback()


async def test_perintah_akun_yang_terkirim_dua_kali_memutus_sesi_sekali(mesin):
    aid = await satu(mesin, """INSERT INTO timbangan_akun (username, nama, role, password_hash, status, perangkat_kode,
        token_version) VALUES ('perintah-uji', 'Uji', 'PETUGAS', 'x', 'nonaktif', 'US', 1) RETURNING id""")
    isi = dict(kunci="perintah-uji-0001", sasaran="profil", nilai=aid, putus_sesi=True, aktifkan=True, sandi_hash=None,
               pelaku="Pemilik")
    for sudah in (False, True):
        async with mesin() as db:
            assert (await services.perintah_akun(db, **isi))["sudah"] is sudah
    assert await satu(mesin, "SELECT status || token_version FROM timbangan_akun WHERE id = :i", i=aid) == "aktif2"
    assert await satu(mesin, "SELECT count(*) FROM timbangan_audit WHERE aksi = 'BANTUAN_CONSOLE'") == 1
