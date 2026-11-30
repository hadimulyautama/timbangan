# Pembacaan sesi saat sinkronisasi

Sinkronisasi tetap memeriksa sesi server sebelum mengirim antrean milik akun
aktif. Bila hasil pembacaan IndexedDB tidak memiliki kiriman akun tersebut
yang belum terkirim, sinkronisasi cukup memperbarui tampilan lokal dan selesai.
Layar baca tidak perlu mengulang GET sesi setiap 15 detik untuk antrean kosong.

Penyaringan akun/status, pemeriksaan sesi, lease lintas tab, kunci idempoten,
urutan kiriman, penolakan dan penyimpanan draf tetap menggunakan jalur native.
Tidak ada cache sesi/izin baru atau perubahan endpoint, server writer,
penimbangan, koreksi, skema maupun perangkat. SSE dan polling cadangan tetap.

Versi aset132 membedakan luring.js baru dari131. Rollback kode/aset ke rilis25
tidak memulihkan DB atau menghapus IndexedDB; kiriman dan draf tetap memakai
format serta kunci yang sama. Kedua versi wajib tetap memeriksa sesi bila ada
kiriman yang akan dikirim.

Uji browser: test_sinkron_kosong_browser.py menjaga antrean kosong, kiriman
terkirim, akun lain, kiriman aktif, sesi berbeda dan sesi gagal, sekaligus
memastikan isian/draf/kunci tetap. Regresi urutan lintas tiket dan PG replay
tetap dijalankan pada fixture terisolasi.
