"""Aturan klaim: siapa boleh memakai tiket, dan kapan ia bebas lagi.

Satu janji yang dijaga di seluruh berkas ini: kegagalan di titik mana pun
paling buruk membuat tiketnya TERTAHAN, bukan stoknya tercatat dua kali.
Karena itu klaim tidak pernah kedaluwarsa sendiri. Yang melepasnya hanya
pernyataan PadiFlow bahwa catatannya memang tidak ada atau sudah dibatalkan.
"""
from __future__ import annotations

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.timbangan.db import sekarang
from app.timbangan.klaim.persistence import dao
from app.timbangan.klaim.persistence.models import DILEPAS, DIPEGANG, PADIFLOW, PANTAU, TERCATAT, KlaimTiket
from app.timbangan import logic
from app.timbangan.models import (TIKET_DITUTUP_PAKSA, TIKET_TERBUKA, TRX_VOID, TimbanganAudit,
                                  TimbanganTransaksi)

#: Alur PadiFlow yang memakai tiket. Dipakai menjelaskan penolakan, bukan
#: menentukan aturan: semua alur berebut tiket dengan cara yang sama.
PEMAKAI = ("penerimaan", "penolakan", "pengiriman", "retur_pelanggan", "retur_supplier", "transfer_pk")


class Tolak(Exception):
    """Penolakan yang boleh dibaca petugas. `kode` untuk mesin, `pesan` untuk orang."""

    def __init__(self, status: int, kode: str, pesan: str, **rincian):
        super().__init__(pesan)
        self.status, self.kode, self.pesan, self.rincian = status, kode, pesan, rincian


def _sibuk(e: DBAPIError) -> bool:
    return getattr(e.orig, "sqlstate", None) == "55P03"


def ringkas(k: KlaimTiket) -> dict:
    return {"kunci": k.kunci, "tiket_id": k.transaksi_id, "kode_tiket": k.kode_tiket, "pemakai": k.pemakai,
            "versi_tiket": k.versi_tiket, "status": k.status, "acuan": k.acuan}


def _pelaku(p: dict | None) -> dict:
    return {"pelaku_id": p["id"], "pelaku_nama": p.get("nama")} if p else {}


def urai_penanda(teks: str) -> tuple[int, int]:
    if not teks:
        return 0, 0
    xid, titik, tid = teks.partition(".")
    if not titik or not (xid.isascii() and xid.isdigit() and tid.isascii() and tid.isdigit()) or len(teks) > 32:
        raise Tolak(422, "PENANDA_TIDAK_SAH", "Penanda perubahan tidak dikenal.")
    return int(xid), int(tid)


async def perubahan(db: AsyncSession, *, sesudah: str, batas: int) -> dict:
    xid, tid = urai_penanda(sesudah)
    # Penanda dari basis data lain (mis. sebelum pindahan) bisa bernomor lebih
    # besar daripada yang pernah ada di sini. Dijawab "tidak ada perubahan",
    # salinannya berhenti diam-diam; jadi pembacanya disuruh mulai dari awal.
    if xid >= await dao.batas_transaksi(db):
        raise Tolak(409, "PENANDA_ASING", "Penanda berasal dari basis data lain. Mulai penyalinan dari awal.")
    baris = await dao.perubahan(db, xid=xid, tid=tid, batas=batas + 1)
    lanjut = len(baris) > batas
    baris = baris[:batas]
    penanda = f"{baris[-1][0]}.{baris[-1][1]['tiket_id']}" if baris else sesudah
    return {"kontrak": 1, "penanda": penanda, "lanjut": lanjut, "perubahan": [isi for _, isi in baris]}


async def baca_tiket(db: AsyncSession, tid: int) -> dict:
    data = await dao.baca_tiket(db, tid)
    if data is None:
        raise Tolak(404, "TIDAK_ADA", "Tiket timbang tidak ditemukan.")
    aktif = await dao.klaim_hidup(db, tid)
    return {"kontrak": 1, **data, "klaim": ringkas(aktif) if aktif else None}


async def _jawab(db: AsyncSession, k: KlaimTiket, *, ulangan: bool) -> dict:
    isi = await dao.baca_tiket(db, k.transaksi_id)
    return {"kontrak": 1, "klaim": ringkas(k), "ulangan": ulangan, **(isi or {})}


async def ajukan(db: AsyncSession, *, tid: int, kunci: str, pemakai: str, versi: int, pelaku: dict | None = None) -> dict:
    """Pegang satu tiket. Kunci yang sama selalu mendapat klaim yang sama."""
    # Klaim salinan pemantau bisa tertinggal sampai semenit. Penerimaan yang
    # baru saja dibatalkan di PadiFlow harus langsung bisa dicatat ulang.
    pemegang = await dao.klaim_hidup(db, tid)
    if pemegang is not None and pemegang.asal == PANTAU:
        from app.timbangan.klaim.business import pantau
        await pantau.selaraskan(db)
    try:
        tiket = await dao.kunci_tiket(db, tid)
        lama = await dao.klaim(db, kunci)
        if lama is not None:
            if (lama.transaksi_id, lama.pemakai, lama.asal) != (tid, pemakai, PADIFLOW):
                raise Tolak(409, "KUNCI_DIPAKAI", "Formulir ini sudah dipakai untuk tiket lain. Buka formulir baru.")
            if lama.status == DILEPAS:
                raise Tolak(409, "KLAIM_DILEPAS", "Pemakaian tiket ini sudah dilepas. Buka formulir baru.")
            return await _jawab(db, lama, ulangan=True)
        if tiket is None:
            raise Tolak(404, "TIDAK_ADA", "Tiket timbang tidak ditemukan.")
        if tiket["status_transaksi"] == TRX_VOID:
            raise Tolak(409, "TIKET_BATAL", f"Tiket {tiket['kode']} sudah dibatalkan di Pos Timbang.")
        if tiket["status_tiket"] == TIKET_DITUTUP_PAKSA:
            raise Tolak(409, "TIKET_DITUTUP", f"Tiket {tiket['kode']} ditutup tanpa timbang keluar.")
        pemegang = await dao.klaim_hidup(db, tid)
        if pemegang is not None:
            raise Tolak(409, "SUDAH_DIPAKAI", f"Tiket {tiket['kode']} sudah dipakai"
                        + (f" sebagai {pemegang.acuan}." if pemegang.acuan else " oleh catatan lain."),
                        klaim=ringkas(pemegang))
        kini = await dao.baca_tiket(db, tid)
        if kini["versi"] != versi:
            raise Tolak(409, "VERSI_BERUBAH", f"Tiket {tiket['kode']} berubah sejak dibuka. Periksa angkanya lagi.",
                        versi=kini["versi"])
        baru = KlaimTiket(kunci=kunci, transaksi_id=tid, kode_tiket=tiket["kode"], pemakai=pemakai,
                          versi_tiket=versi, status=DIPEGANG, asal=PADIFLOW, **_pelaku(pelaku))
        db.add(baru)
        await db.flush()
        jawaban = await _jawab(db, baru, ulangan=False)
        await db.commit()
        return jawaban
    except IntegrityError as e:
        # Kunci yang sama untuk dua tiket pada saat bersamaan: baris tiketnya
        # berbeda, jadi hanya kunci utama tabel klaim yang mempertemukannya.
        await db.rollback()
        raise Tolak(409, "KUNCI_DIPAKAI", "Formulir ini sedang dipakai untuk tiket lain. Coba lagi.") from e
    except DBAPIError as e:
        await db.rollback()
        if _sibuk(e):
            raise Tolak(409, "TIKET_SIBUK", "Tiket sedang diubah di Pos Timbang. Coba lagi sebentar.") from e
        raise


async def _ambil(db: AsyncSession, kunci: str) -> KlaimTiket:
    k = await dao.klaim(db, kunci, kunci_baris=True)
    # Klaim salinan pemantau mengikuti tabel PadiFlow, bukan perintah API.
    if k is None or k.asal != PADIFLOW:
        raise Tolak(404, "KLAIM_TIDAK_ADA", "Klaim tiket tidak ditemukan.")
    return k


async def pastikan_tercatat(db: AsyncSession, *, kunci: str, acuan: str) -> dict:
    """PadiFlow: catatannya sudah tersimpan, dengan kode `acuan`."""
    k = await _ambil(db, kunci)
    if k.status == DILEPAS:
        raise Tolak(409, "KLAIM_DILEPAS", "Klaim sudah dilepas; catatan PadiFlow perlu diperiksa Admin.")
    if k.status == TERCATAT and k.acuan != acuan:
        raise Tolak(409, "ACUAN_BERBEDA", f"Klaim sudah tercatat sebagai {k.acuan}.")
    if k.status == DIPEGANG:
        k.status, k.acuan, k.tercatat_pada = TERCATAT, acuan, sekarang()
        await db.commit()
    return {"kontrak": 1, "klaim": ringkas(k)}


async def lepas(db: AsyncSession, *, kunci: str, alasan: str) -> dict:
    """PadiFlow: catatannya tidak jadi dibuat, atau sudah dibatalkan di sana."""
    k = await _ambil(db, kunci)
    if k.status != DILEPAS:
        k.status, k.alasan_lepas, k.dilepas_pada = DILEPAS, alasan, sekarang()
        await db.commit()
    return {"kontrak": 1, "klaim": ringkas(k)}


async def _ikuti(db: AsyncSession, tid: int, k: KlaimTiket) -> bool:
    """Akibat pemakaian pada tiketnya sendiri. Tiket milik aplikasi ini, jadi
    PadiFlow menyatakan faktanya dan yang mengubah tetap di sini. Aman diulang.

    → False bila data acuannya belum sampai ke sini; PadiFlow mengulang nanti.
    """
    from app.timbangan import service
    isi = k.rincian or {}
    tutup = isi.get("tutup_paksa") if k.pemakai == "penolakan" else None
    pelanggan = isi.get("pelanggan_id") if k.pemakai == "pengiriman" else None
    if not tutup and not pelanggan:
        return True
    trx = await db.get(TimbanganTransaksi, tid, populate_existing=True)
    if trx.status_transaksi == TRX_VOID:
        return True
    if tutup and trx.status_tiket == TIKET_TERBUKA:
        # Keputusan pemilik 4 Oktober 2026: PK luar yang ditolak PadiFlow tidak
        # menunggu timbang kedua. Pagar "sudah ditaut" sengaja tidak berlaku,
        # sebab penolakan itulah yang menautnya.
        trx.status_tiket, trx.tutup_paksa_alasan = TIKET_DITUTUP_PAKSA, str(tutup)
        service._kosongkan_hasil(trx)
        await _audit(db, trx, k, "TUTUP_PAKSA", trx.tutup_paksa_alasan)
        await service._sinkronkan_proses_bersama(db, trx)
    if pelanggan and trx.arah == logic.KELUAR and trx.pelanggan_id is None:
        if not await dao.pelanggan_ada(db, pelanggan):
            return False
        trx.pelanggan_id, trx.pihak_nama = pelanggan, isi.get("pelanggan") or trx.pihak_nama
        await _audit(db, trx, k, "KOREKSI_PIHAK", f"Pelanggan mengikuti {k.acuan} di PadiFlow")
    return True


async def _audit(db: AsyncSession, trx, k: KlaimTiket, aksi: str, ringkasan: str) -> None:
    akun = await dao.akun_pengguna(db, k.pelaku_id)
    db.add(TimbanganAudit(akun_id=akun, akun_nama=(k.pelaku_nama or "PadiFlow")[:100], aksi=aksi, entitas="transaksi",
                          entitas_id=trx.kode, ringkasan=ringkasan))


async def _laporkan_satu(db: AsyncSession, b: dict) -> str:
    """Satu pemakaian menurut PadiFlow. PadiFlow yang tahu; di sini dicatat apa adanya."""
    tid, kunci, keadaan = b["tiket_id"], b["kunci"], b["keadaan"]
    tiket = await dao.kunci_tiket(db, tid)
    lama = await dao.klaim(db, kunci, kunci_baris=True)
    if lama is not None and (lama.transaksi_id != tid or lama.asal != PADIFLOW):
        return "bentrok"
    if keadaan == DILEPAS:
        if lama is None and tiket is None:
            return "tiket_tidak_ada"
    else:
        if tiket is None:
            return "tiket_tidak_ada"
        pemegang = await dao.klaim_hidup(db, tid)
        if pemegang is not None and pemegang.kunci != kunci:
            if pemegang.asal != PANTAU:
                return "bentrok"
            await db.delete(pemegang)
            await db.flush()
    k = lama
    if k is None:
        versi = (await dao.baca_tiket(db, tid))["versi"]
        k = KlaimTiket(kunci=kunci, transaksi_id=tid, kode_tiket=tiket["kode"], versi_tiket=versi, asal=PADIFLOW)
        db.add(k)
    berubah = k.status != keadaan
    k.status, k.pemakai = keadaan, b["pemakai"]
    k.acuan = b.get("acuan") or k.acuan
    if b.get("rincian") is not None:
        k.rincian = b["rincian"]
    for nama, nilai in _pelaku(b.get("pelaku")).items():
        setattr(k, nama, nilai)
    if keadaan == DILEPAS:
        if berubah:
            k.dilepas_pada, k.alasan_lepas = sekarang(), b.get("alasan") or "Tidak lagi dipakai di PadiFlow"
    else:
        k.dilepas_pada = k.alasan_lepas = None
        if keadaan == TERCATAT and berubah:
            k.tercatat_pada = sekarang()
        if not await _ikuti(db, tid, k):
            return "sibuk"
    await db.flush()
    return "ok"


async def laporkan(db: AsyncSession, *, baris: list[dict], hidup: int | None) -> dict:
    """Pemakaian tiket menurut PadiFlow, sekaligus banyak. Aman diulang.

    `hidup` hanya dikirim bila PadiFlow tak punya laporan tertunda dan setiap
    alurnya wajib klaim. Jumlah yang sama berarti kedua catatan lengkap, dan
    sejak itu penjaga di sini tidak membaca tabel PadiFlow lagi.
    """
    hasil = {}
    for b in baris:
        try:
            async with db.begin_nested():
                hasil[b["kunci"]] = await _laporkan_satu(db, b)
        except IntegrityError:
            hasil[b["kunci"]] = "bentrok"
        except DBAPIError as e:
            if not _sibuk(e):
                raise
            hasil[b["kunci"]] = "sibuk"
    jawab = {"kontrak": 1, "hasil": hasil}
    if hidup is not None:
        di_sini = await dao.hidup_padiflow(db)
        if di_sini == hidup:
            await dao.tandai_lengkap(db)
        jawab.update(hidup=di_sini, cocok=di_sini == hidup)
    await db.commit()
    return jawab


async def daftar_hidup(db: AsyncSession, *, sesudah: str, batas: int) -> dict:
    baris = await dao.hidup_padiflow(db, sesudah=sesudah, batas=batas)
    return {"kontrak": 1, "klaim": [{"kunci": k, "tiket_id": t, "pemakai": p} for k, t, p in baris]}


async def sambungan(db: AsyncSession) -> dict:
    return {"kontrak": 1, "aplikasi": "teraflow", "basis": await dao.identitas_basis(db),
            "penjaga": "klaim" if await dao.lengkap(db) else "lama"}
