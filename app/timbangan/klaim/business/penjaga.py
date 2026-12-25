"""Penjaga baru: boleh tidaknya tiket diubah, dijawab dari klaim saja.

Pada tahap 2 putusannya hanya DIBANDINGKAN dengan penjaga lama
(`tautan_produksi.py`). Yang menahan tombol tetap penjaga lama.
"""
from __future__ import annotations

from app.timbangan.klaim.persistence.models import DILEPAS, TERCATAT

BATAL, UBAH, HAPUS = "batal", "ubah", "hapus"
#: Dipakai di layar catatan, bukan untuk petugas.
ARTI = {BATAL: "membatalkan, menutup paksa, atau mengoreksi identitas", UBAH: "mengganti pihak atau jenis barang",
        HAPUS: "menghapus permanen"}

#: Riwayat yang tetap menahan penghapusan walau sudah dibatalkan: catatannya
#: di PadiFlow masih menunjuk tiket ini.
_BERIWAYAT = {"penerimaan", "penolakan", "retur_supplier"}


def tertahan(klaim, *, perjalanan_pk: bool) -> dict[str, bool]:
    """`True` = tindakan harus ditolak. `klaim` = semua klaim tiket ini, termasuk yang dilepas."""
    hidup = [k for k in klaim if k.status != DILEPAS]
    ubah = perjalanan_pk or bool(hidup)
    return {
        # Pengajuan retur supplier yang belum keluar gudang belum menyentuh
        # stok; tiketnya masih boleh dibatalkan seperti selama ini.
        BATAL: perjalanan_pk or any(k.status == TERCATAT or k.pemakai != "retur_supplier" for k in hidup),
        UBAH: ubah,
        HAPUS: ubah or any(k.pemakai in _BERIWAYAT for k in klaim),
    }


#: Beda yang memang disengaja; menunggu keputusan pemilik sebelum penjaga
#: baru menggantikan yang lama.
PENERIMAAN_BATAL = "penerimaan_sudah_dibatalkan"
RETUR_SELESAI = "retur_supplier_sudah_keluar"
TAK_DIKENAL = "tak_dikenal"
GANDA = "pemakaian_ganda"


def sebab(tindakan: str, *, lama: bool, klaim) -> str:
    hidup = [k for k in klaim if k.status != DILEPAS]
    if (lama and tindakan in (BATAL, UBAH) and not hidup
            and any(k.pemakai in ("penerimaan", "penolakan") for k in klaim)):
        return PENERIMAAN_BATAL
    if (not lama and tindakan == BATAL and hidup
            and all(k.pemakai == "retur_supplier" and k.status == TERCATAT for k in hidup)):
        return RETUR_SELESAI
    return TAK_DIKENAL
