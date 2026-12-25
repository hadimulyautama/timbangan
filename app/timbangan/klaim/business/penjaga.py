"""Boleh tidaknya tiket diubah, dijawab dari klaim saja."""
from __future__ import annotations

from app.timbangan.klaim.persistence.models import DILEPAS, TERCATAT

#: Riwayat yang tetap menahan penghapusan walau sudah dibatalkan: catatannya
#: di PadiFlow masih menunjuk tiket ini.
_BERIWAYAT = {"penerimaan", "penolakan", "retur_supplier"}

#: Pengajuan retur yang barangnya belum bergerak belum menyentuh stok.
_BELUM_STOK = ("retur_supplier", "retur_pelanggan")


def menahan(klaim) -> list:
    """Klaim yang melarang tiketnya dibatalkan, ditutup paksa, atau dikoreksi identitasnya."""
    return [k for k in klaim if k.status != DILEPAS and (k.status == TERCATAT or k.pemakai not in _BELUM_STOK)]


def bertaut(klaim, *, termasuk_riwayat: bool) -> list:
    """Hubungan yang melarang ganti pihak/jenis; dengan riwayat, juga melarang hapus permanen."""
    retur = [k for k in klaim if k.status != DILEPAS and k.pemakai == "retur_supplier"]
    # Klaim yang dilepas sebelum sempat tercatat tidak meninggalkan catatan.
    return retur or [k for k in klaim if termasuk_riwayat and k.acuan and k.pemakai in _BERIWAYAT]


def sebutan(klaim) -> list[str]:
    return [k.acuan or "catatan yang sedang disimpan" for k in klaim]
