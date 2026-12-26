# Pembaca Rust detail Pengiriman dan Transfer PK tertaut

Baseline TeraFlow #110 `2795897b81fbee1b134181aad0bcd6779ea2e5b7`, tree `792db65144c7f959c5892aff2fc4c391ea218163`. PadiFlow tetap #188 `a7f91314362f88f056e1544077e11256b415fc8b` dengan tree `e296a4e5461930716a5487abc35b828647ddd7a0`. Paket ini memindahkan I/O lokal dua pembaca yang sudah React ke Rust; tidak menambah writer atau mengubah kontrak HTTP React.

## Satu pembacaan lokal, penyajian kanonis

Endpoint internal Rust `/api/v1/detail-tertaut` memakai bukti sesi/perusahaan Native existing, path khusus dan parameter kind shipping/pk. Use case memeriksa aktor, peran, ID dan jenis sebelum repository. Satu koneksi/transaksi PostgreSQL REPEATABLE READ/READ ONLY memeriksa ruang DB serta akun/akses produk efektif, lalu satu SELECT bisnis memproyeksikan tiket, angka tersimpan, snapshot, orang, cetak, binding dan receipt yang diperlukan. Tidak memakai koneksi kedua untuk pemeriksaan ruang atau ORM bayangan.

Adapter mempertahankan representasi Numeric(asdecimal=False), format waktu dan komposisi Native yang sama. Angka fisik/tara tidak dihitung ulang. Kelompok acuan tetap melalui helper murni pengiriman.kelompok; data lot PK tetap snapshot lokal. Permukaan JSON React dan endpoint publik #109/#110 tetap contract1. Header X-TeraFlow-Detail-Reader menunjukkan laravel-rust atau native-readonly.

Pengiriman memilih receipt yang sama dengan versi tiket Native: revisi dan updated_at UTC, termasuk nol atau enam digit mikrodetik. Versi sumber tetap opaque; tidak dipakai sebagai angka revisi baru. Setelah transaksi Rust selesai, helper binding existing melakukan satu GET PadiFlow dengan pemeriksaan integrasi Native yang tetap berlaku. GET itu tidak mengirim ACK atau mengambil alih penulis acuan. PK tidak memanggil PadiFlow saat membaca/refresh. Status tersimpan, selesai timbang, konfirmasi acuan dan penyelesaian perjalanan tetap berbeda.

## Akses, batas dan fallback

Native tetap gerbang sesi sebelum dan sesudah pembacaan. Rust mencocokkan perusahaan/ruang DB, profil aktif dan versinya, akun bersama, perusahaan/produk aktif, keanggotaan dan peran produk efektif. Peran produk tidak diasumsikan selalu sama dengan peran master. Pagar ruang perusahaan existing dipertahankan; tidak menambah role database, grant, skema atau kebijakan akses baru.

Pembaca ini dan pembaca retur tidak lagi memakai penjaga sidik berkas. Penjaga itu diam-diam mematikan jalur Rust setiap kali `service.py` berubah, walau perubahannya tidak menyentuh rincian. Penggantinya uji banding `tests/pg/test_rincian_tertaut_rust.py`: jawaban Rust dan Python harus sama untuk setiap keadaan tiket (butuh `UJI_PG_URL` dan `TERAFLOW_RUST_BIN`). Antrean, Rekap, rincian Partai/Timbang Bebas/Pengiriman/Transfer, serta formulir lanjut Partai dan timbang kedua mengikuti pola yang sama lewat `tests/pg/test_bacaan_rust.py`. Pembaca baru tidak boleh memakai penjaga sidik lagi. Bentuk legacy yang tidak didukung tetap pemilik Native. Validasi snapshot PK dilakukan sebelum penyajian, seperti #110. Tampilan React, perangkat, antrean, callback, receipt dan seluruh writer tetap sama. Fungsi binding GET hanya dipisahkan dari I/O lokal agar tiket/binding tidak dibaca ulang; writer/ACK/preview tidak berubah.

TERAFLOW_RUST_LINKED_DETAIL default1, tetap menghormati flag UI masing-masing. Saat flag0, capability detail_tertaut_v1 tidak tersedia, binary lama, proses gagal atau pembacaan belum sah, pembaca Native dipertahankan. Tidak ada pembandingan Native/Rust ganda pada jalur sukses produksi. Fallback kegagalan baca boleh membaca Native; paket ini tidak menangani atau mengulang kiriman Simpan.

Rollback ke #110 tidak menurunkan skema dan memakai endpoint/JSON/aset React yang sama, sehingga tab lama tetap kompatibel. Binary lama tanpa capability diuji untuk memilih Native sebelum dispatch API baru. Health menampilkan X-TeraFlow-Linked-Readers laravel-rust-ready atau native; kesiapan UI tetap dilaporkan terpisah.

## Bukti delta dan kinerja

Oracle pengujian berasal dari dua file publik pada exact #110, dengan blob/hash dicocokkan melalui konektor resmi. Pembandingan seluruh respons hanya berjalan pada fixture. PK terbuka/selesai/perlu Admin/historis, data kosong, snapshot salah, tanpa sesi/perusahaan salah, dan Pengiriman dengan acuan8/10ton versus hasil fisik8ton serta ACK pending/confirmed/stale diuji pada dua perusahaan.

Gerbang membuktikan tidak ada kueri bisnis Native kedua pada sukses Rust. Pemeriksaan izin integrasi Native untuk GET binding tetap berjalan; tidak dikeluarkan demi angka benchmark. GET berulang/paralel tidak mengubah semua155 tabel bisnis. Uji tambahan mencakup produk/peran master berbeda, platform role, pencabutan izin, perubahan peran setelah snapshot sebelum respons, source pin, outage, binary tanpa capability, timestamp UTC/mikrodetik dan versi sumber kosong/0/string opaque.

Benchmark hangat tujuh sampel per pembaca/perusahaan mencatat median PK Native sekitar10,4–10,7ms versus Rust4,4ms; Pengiriman Native sekitar41,8–44,8ms versus Rust30,7–31,1ms. Ini pengukuran fixture cloud, bukan jaminan latensi produksi atau alat fisik.

Browser Chromium390/1280 memakai alur React yang sama melalui Riwayat/Detail/refresh/jejak. Source frontend dan aset tetap identik #110; bukti frontend yang identik dipakai kembali. Uji baru hanya delta reader dan gerbang wajib, tanpa CI penuh. Tidak ada iPhone fisik, perubahan perangkat, transaksi Beta/produksi atau data hidup untuk pengujian. Fixture milik runner dibersihkan setelah bukti disimpan.

Transfer manual G1→G2, Catat transfer langsung PadiFlow, perjalanan armada PK dan Pengiriman reguler bersiklus tetap kontrak berbeda. Paket tidak mengubah pengecualian barang keluar di bawah satu ton, bobot lot, stok, audit, identitas siklus atau satu siklus satu tiket/riwayat. Cakupan penulis standar mandiri tetap20/20; writer integrasi, fallback legacy dan perangkat tidak dinyatakan ikut bermigrasi.

## Riwayat cetak

Snapshot internal memuat oleh_id tiap baris cetak agar penyajian petugas PK tetap kanonis. Kolom publik cetak tetap enam field yang sama. Aktor kosong sah dan nama tidak ditebak. Binary #111 lama tanpa field tambahan jatuh kembali ke Native pada tiket bercetak; tidak ada query bisnis Native tambahan pada sukses binary baru. Uji delta mencakup cetak pertama/ulang, dua petugas dan null, dua perusahaan, GET paralel, browser390/1280, flag dan mixed-binary.
