# Fixture master operator

Pakai hanya workflow manual `uji.yml`, `cakupan=master-baca`. PostgreSQL,
browser dan source pasangan dipin pada workflow. Fixture memakai dua database
loopback `uji_rust_tf_a/b`, menolak seed ulang dan membersihkan miliknya pada
langkah `always()`. Tidak menerima URL database produksi. Artefak hanya
`evidence/`; cookie dan secret fixture tetap di `private/` runner sementara.

`parity.py`: seluruh kolom/aturan/tara serta HTML GET pada tiga peran.
`boundaries.py`/`snapshot_race.py`: isolasi, pencabutan sesi, perubahan master,
transaksi baca saja, lock terbatas, worker mati dan native fallback.
`image_suite.py`: rebuild baseline → kandidat → baseline → modul dimatikan.
`browser_suite.py`: Chromium/WebKit, 320/390/1440, klik asli dari Beranda,
Back/refresh, pilihan/tara sama, PWA offline/pulih tanpa Submit.
`benchmark.py`: n100 per varian/jalur/konkurensi 1/4, 2.000 GET total; waktu
ASGI lengkap, bukan jaringan produksi. p99 deskriptif, bukan SLO produksi.
Browser memakai profil TeraFlow existing `profil_browser.konteks`, dengan
preferensi aksesibilitas `reduced_motion=reduce`. AbortError native Chromium
headless pada Back bertransisi tercatat pada artefak diagnosis sebelumnya;
menunggu animasi saja tidak mengatasinya. Tidak ada filter `pageerror` atau
perubahan CSS produk. Animasi default pada perangkat fisik belum diverifikasi.
Query native tidak mencakup SQL child Rust; keduanya disebut terpisah pada
receipt. CPU/RSS proses bukan pengukuran CPU/I/O PostgreSQL atau RAM image.

Seluruh fingerprint tabel bisnis/skema/akun harus tetap sama setelah tes.
Hanya seeding dan mutasi sintetis terarah yang diizinkan pada fixture milik
runner, dikembalikan sebelum fingerprint dan dihapus saat selesai.
