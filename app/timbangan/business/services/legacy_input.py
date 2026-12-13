"""Canonical Native input parsers moved intact out of HTTP routes."""
from __future__ import annotations
import math
from datetime import datetime
from zoneinfo import ZoneInfo
from app.config import settings
from app.timbangan import logic

def _angka(teks: str | None, bawaan: float = 0.0) -> float:
    """Terima '13.600', '13,600', '13600', '0.250' — petugas mengetik apa adanya.

    Satu titik dengan tiga angka di belakangnya ambigu: '13.600' berarti tiga
    belas ribu enam ratus, tetapi '0.250' berarti seperempat kilogram. Yang
    membedakan adalah angka di depan titik — tidak ada orang yang menulis
    '0.250' untuk maksud dua ratus lima puluh.

    Salah menebak di sini berakibat fatal: tara 0,25 kg yang terbaca 250 kg
    membuat setiap transaksi gabah ditolak sebagai mustahil.
    """
    if teks is None:
        return bawaan
    bersih = str(teks).strip().replace(" ", "")
    if not bersih:
        return bawaan

    if "," in bersih:
        # Koma dipakai desimal → titik pasti pemisah ribuan.
        bersih = bersih.replace(".", "").replace(",", ".")
    elif bersih.count(".") > 1:
        # '1.234.567' — hanya mungkin pemisah ribuan.
        bersih = bersih.replace(".", "")
    elif bersih.count(".") == 1:
        depan, belakang = bersih.split(".")
        ribuan = len(belakang) == 3 and depan.lstrip("-+").lstrip("0") != ""
        if ribuan:
            bersih = bersih.replace(".", "")
    try:
        n = float(bersih)
    except ValueError:
        raise logic.ValidasiError("Angka tidak sah. Periksa berat, tara, dan nilai nota yang diisi.") from None
    # "nan" dan "inf" LOLOS `float()` — itulah lubangnya. NaN lalu membuat
    # SETIAP perbandingan bernilai salah, jadi kekurangan 10 ton lolos sebagai
    # NORMAL: batas atas dan batas bawah sama-sama tak terlampaui, karena
    # perbandingan dengan NaN memang selalu False. Temuan QA T-08.
    if not math.isfinite(n):
        raise logic.ValidasiError("Angka harus berupa nilai yang terbatas; NaN dan tak hingga tidak dapat dipakai.")
    return n

def _karung(teks, bawaan=0):
    # Jangan potong pecahan menjadi integer atau menukar teks keliru dengan
    # jumlah lama. Layanan menolak nilai negatif, pecahan, dan di luar batas.
    if teks is None or not str(teks).strip():
        return bawaan
    return _angka(teks, -1)

def _waktu_operator(teks: str | None) -> datetime | None:
    """Jam yang boleh dikoreksi petugas bila ia mencatat terlambat.

    **Hasilnya WAJIB berzona.** Isian `datetime-local` di peramban mengirim
    angka polos tanpa zona — "2026-08-31T09:15" — dan angka itu adalah waktu
    setempat, WIB. Bila diserahkan apa adanya ke kolom `timestamptz`,
    Postgres menafsirkannya memakai zona sesinya (UTC di Railway), sehingga
    ketikan 09:15 pagi tersimpan sebagai 09:15 UTC lalu tampil kembali
    sebagai 16:15 sore. Tepat tujuh jam meleset, dan meyakinkan.

    Kesalahan itu tidak terlihat di pengujian maupun di SQLite: uji mengirim
    kolom ini kosong sehingga jatuh ke `sekarang()` yang memang berzona, dan
    SQLite menyimpan tanpa zona sehingga angkanya kembali apa adanya. Ia
    hanya muncul di Postgres, yaitu di produksi.
    """
    if not teks:
        return None
    for pola in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(teks, pola).replace(
                tzinfo=ZoneInfo(settings.app_timezone)
            )
        except ValueError:
            continue
    return None
