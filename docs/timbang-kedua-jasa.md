# Timbang kedua Barang Masuk Jasa

Irisan ini melanjutkan formulir timbang kedua reguler dari produksi #59. Hanya tiket MASUK, jasa, DUA_KALI, TERBUKA, AKTIF yang memiliki pelanggan dan tidak memiliki pemasok, pengiriman_pk_id, pengiriman_snapshot atau lintasan_transfer yang dapat memakai formulir baru. Partai, Pengiriman, Retur dan Transfer tetap di luar irisan ini.

TERAFLOW_REACT_TIMBANG_KEDUA_JASA dan TERAFLOW_RUST_TIMBANG_KEDUA_JASA bawaan nonaktif. Flag pertama membuka formulir jasa di atas flag timbang kedua yang sudah ada; flag kedua mengizinkan hasil pembacaan Rust jasa. Bila flag Rust mati atau pembaca gagal, pembacaan Native tetap tersedia. Bila flag formulir mati, mode=native tetap melanjutkan tiket. Pengaktifan kedua flag dilakukan hanya melalui rilis resmi setelah gerbang sintetis lulus.

Identitas pemilik berasal dari pelanggan tersimpan pada tiket. Proyeksi internal menyertakan ID pihak untuk memeriksa cakupan; formulir publik hanya menerima nama dan penanda jasa, tanpa field ID pelanggan pada Simpan. Formulir menampilkan Pemilik barang, Sopir, JASA — titipan pelanggan dan Dokumen titipan.

Perhitungan/pratinjau, akses akun/perusahaan, penulis Native, antrean offline/perangkat, kunci kiriman dan replay tidak berubah. Query Rust tetap satu tiket dan maksimal baris muatan pertama untuk tampilan; baris historis lain tetap ditangani penulis kanonis. Pelanggan berbeda dibaca dari tiket masing-masing; perubahan status atau identitas tidak diperbolehkan oleh isian browser.

Validasi terarah mencakup HTTP dari Tiket Aktif hingga Detail, pelanggan berbeda, status/sesi berubah, fallback kedua flag, kesetaraan proyeksi PostgreSQL dan Native, Rust autentik serta browser 390/1280 dengan pemulihan offline. Fixture hanya dibuat dalam database kosong bernama tf_second_jasa_owned pada loopback. Cleanup dibatasi sumber daya fixture yang dibuat gerbang. Tidak ada transaksi pengujian di produksi, CI penuh, artifact/cache upload, atau lingkungan Railway baru.
