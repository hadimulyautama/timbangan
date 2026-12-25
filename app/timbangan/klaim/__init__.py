"""Pintu tiket untuk PadiFlow: versi, catatan perubahan, dan klaim.

Disiapkan untuk pemisahan basis data (keputusan pemilik 25 Desember 2026).
Selama basis datanya satu, PadiFlow mengunci baris tiket langsung supaya truk
yang sama tak tercatat dua kali. Kunci seperti itu tidak menyeberang ke basis
data lain; penggantinya KLAIM, yang disimpan dan diperiksa di sini.

Belum ada pemanggilnya. Selama `TERAFLOW_INTERNAL_TOKEN` tidak disetel,
seluruh alamatnya menjawab 404.
"""
