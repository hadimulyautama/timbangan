# Formulir React timbang kedua Transfer Internal manual

Paket UI ini melengkapi keluarga Transfer Internal manual Dua Kali yang formulir pertamanya sudah React. Cakupan: tiket terbuka/aktif, satu muatan TRANSFER, lintasan G1→G2 tersimpan versi 1 menuju gudang atau silo, tanpa hubungan pengiriman, pembelian, retur atau siklus bersama. Predicate memakai policy writer manual existing dan pembacaan pointer lintas aplikasi; tidak menciptakan kontrak baru. SQLite mempertahankan render Native.

Formulir menampilkan lintasan snapshot, bacaan pertama, karung dan tara tersimpan. Lintasan bukan selector dan tidak diambil ulang dari nama master. Operator mengisi bacaan kedua truk kosong, melihat pratinjau kanonis, menyimpan sementara atau menyelesaikan tiket yang sama, lalu melihat Detail/Riwayat. Transfer manual tidak memakai dokumen supplier atau pembanding PadiFlow. PadiFlow tetap pemilik acuan normatif di jalur yang memang terintegrasi; hasil ukur fisik tetap milik TeraFlow.

Tidak ada perubahan writer, perhitungan, receipt, skema, otorisasi, perangkat, offline, callback, stok atau transaksi integrasi. `attachLegacyQueue` tetap satu-satunya pengirim React. Field aksi tetap `kunci`, `berat_kg`, `waktu`, `jumlah_karung`, `tara_per_karung_kg`, `catatan`, `aksi`. Native HTML mempertahankan proof receipt existing. Preview adalah baca-saja; tidak menjadi hasil resmi.

## Aktivasi dan fallback

`TERAFLOW_REACT_TIMBANG_KEDUA=1` existing dan aset frontend harus siap. Subflag `TERAFLOW_REACT_TIMBANG_KEDUA_TRANSFER` default `1`; nilai `0` mengembalikan pemilihan layar Native sebelum form baru dibuka. Header health `X-TeraFlow-Second-Transfer-UI: react-ready` menunjukkan kesiapan shell/subflag, bukan bukti bahwa setiap tiket cocok guard. API menolak scope yang berubah dan mengembalikan redirect Native untuk tiket di luar cakupan. `?mode=native`, no-JS dan fallback kegagalan pemuatan mempertahankan form lama. Reader form Rust yang belum mendukung Transfer tetap memakai pembacaan kebijakan Native existing; writer tetap Rust existing.

Rollback kode/aset ke #104 tidak menurunkan skema atau receipt. Tab React yang telah dimuat mengirim field antrean existing ke writer yang sama; tab Native #104 yang telah mengantre dapat menyinkronkan pada versi baru dengan key/document/origin yang sama. Jangan menghapus storage atau membuat intent pengganti setelah ACK tidak pasti. Lantai rollback receipt HTML Partai tetap #104, Retur #103, Mandiri #102 dan Bebas #101.

## Koreksi kompatibilitas SQLite Partai

GET HTML Partai #104 membuat snapshot PostgreSQL tanpa memeriksa dialek. Fixture SQLite tidak mempunyai fungsi PostgreSQL itu. GET kini membuat proof hanya pada PostgreSQL; SQLite tetap render Native tanpa proof palsu. Tidak mengubah POST atau proof PostgreSQL, tidak ada bukti insiden PostgreSQL produksi. Tes terarah `test_partai_ringkasan_riwayat_konfirmasi_dan_isian_bermakna_sama` meliputi Partai Masuk dan Partai Keluar lama yang masih terbuka. Delta PostgreSQL tetap memeriksa proof nyata dan retry satu audit append.

## Verifikasi terarah

Harness `scripts/rust_save/transfer_second_ui_entry.py` hanya menerima database loopback disposable perusahaan 41/42. API memeriksa snapshot immutable, preview tanpa mutasi, field set, guard/tenant/sesi, retry paralel dan invariansi stok/order/receipt PadiFlow. Browser Chromium sintetis 390/1280 menempuh formulir pertama → Tiket Aktif → timbang kedua → Simpan sementara → Selesai → Detail/Riwayat, dan ACK hilang. Pemulihan memuat source/aset exact #104 sebelum cutover tab Native luring ke kandidat. Bukti writer identik sebelumnya dipakai kembali; tidak menjalankan CI penuh. Chromium bukan perangkat timbangan atau iPhone fisik.
