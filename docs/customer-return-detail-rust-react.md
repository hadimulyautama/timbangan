# Detail Retur Pelanggan: React dan snapshot Rust

Baseline #113 b86b6675937ac77369a832357f62c316573ddf1b, tree 8f68d31ba696d4eacec6873d31febdd96660800a. Paket melanjutkan pembaca Retur Pemasok, tidak mengulangnya.

## Alur baca dan kepemilikan

Riwayat → detail Retur Masuk pelanggan → pengiriman asal/rincian barang → hasil fisik/pemeriksaan/penerimaan → refresh → jejak/cetak. Koreksi, finalisasi, pemeriksaan, cetak dan callback tetap pada alur serta otorisasi Native existing. Tidak memindahkan langkah operator antar aplikasi atau menambah aksi protokol. PadiFlow tetap pemilik pengajuan, acuan normatif, pemeriksaan, penerimaan dan stok. TeraFlow memiliki hasil ukur/tara tersimpan. Pencocokan sesuai belum berarti diterima; saldo gudang terkini tidak diturunkan dari bobot tiket.

GET detail-retur-pelanggan membaca snapshot lokal Rust dan GET detail_retur PadiFlow existing. Transaksi lokal sudah selesai sebelum hop sumber. Tidak memverifikasi, menerima stok atau mengirim ulang callback. Metadata asal memakai FK/ID eksplisit, bukan nama/pelat/tanggal/kedekatan bobot. Tarif/field tambahan tidak ikut DTO operasional.

Retur curah20kg dari asal50kg adalah fixture kontrak: sumber asal50 tetap, penerimaan20 satu kali, sisa kuota30. Pembaca hanya menampilkan field sumber yang tersedia; sisa30 bukan field baru pada wire dan tidak dihitung di frontend. Nol karung tetap tanpa karung, tidak dibuat pecahan karung. Tara toleransi PadiFlow bukan potongan hasil fisik TeraFlow.

## Batas dan arsitektur

Arah RETUR_MASUK dengan master RETUR_PELANGGAN, Dua Kali, pelanggan tersimpan, nonjasa/nonpartai, tanpa snapshot Pengiriman/Transfer/PK atau binding siklus. Tiket terbuka/selesai/historis mempertahankan arti status. Pemeriksaan atau struktur tidak didukung mempertahankan halaman Native utuh. Penulis standar mandiri tetap20/20 dan keluarga formulir10/10 menurut definisi inventaris; writer integrasi, legacy/perangkat dan aksi administratif tidak dinyatakan selesai.

Endpoint/presentation memegang JSON/scope, persistence Native adapter memakai komposisi dan policy existing, Rust use case/DAO memakai pagar tenant/profil/peran dan satu transaksi REPEATABLE READ READ ONLY. Satu kolom SQL customer_ref hanya masuk DTO internal kind baru; DTO tiga pembaca terdahulu tidak berubah. HTML tetap membaca metadata routing tipis existing tanpa query routing tambahan. Nilai tersimpan tidak dihitung ulang.

rincian_retur.status_sumber adalah ekstraksi bagian GET/label/acuan dari helper Native lama. Query orang/cetak tetap di baca Native; hasilnya dibandingkan oracle source publik #113. Rust mengambil metadata itu dalam snapshot sehingga tidak membaca tabel bisnis Native kedua pada sukses. Sumber/format, klien otorisasi dan helper lama dijaga hash. Cookie produksi_lihat dan pemisahan izin dua aplikasi dipertahankan. Endpoint PadiFlow #188 detail pelanggan tetap mensyaratkan peran existing can_see_financials: Operator melihat hasil fisik lokal dengan sumber dibatasi, Admin sah dapat melihat rincian/receipt. Paket tidak membuka izin baru atau menganggap semua data operasional bebas dibaca. Detail lokal tetap dapat dibaca jika rincian sumber dibatasi/tidak pasti.

## Kompatibilitas

TERAFLOW_REACT_CUSTOMER_RETURN_DETAIL default1; off memilih halaman Native. TERAFLOW_RUST_CUSTOMER_RETURN_DETAIL default1 bersama capability detail_customer_return_v1 dan guard sumber; off/outage/binary lama memilih proyeksi Native. Global flag pembaca tertaut tetap dihormati. Scope/identitas diperiksa server; perubahan role sesudah snapshot ditolak sebelum payload dikirim.

Frontend baru dengan route backend lama404 kembali mode=native; tujuan kembali default Riwayat lokal aman. Tab lama/klien tanpa fitur tetap dapat memakai Native. Tidak ada downgrade skema, receipt, audit atau stok saat rollback ke #113. Ini bukan pengujian redeploy image lama ke produksi.

## Bukti dan batas

Uji delta pada dua perusahaan/operator/Admin, Native helper sebelum refaktor dan HTTP source PadiFlow188 tree e296a4e5461930716a5487abc35b828647ddd7a0. Entry operator Chromium390/1280 mencakup Riwayat→Detail→refresh→asal/receipt→jejak/cetak dan fallback backend lama. Bukan iPhone fisik atau perangkat timbang.

Bukti yang identik dipakai kembali. Hanya delta UI/pembaca/kompatibilitas, regresi pembaca berbagi snapshot dan gerbang resmi; tidak CI penuh, data Beta/produksi atau biaya/akses baru. Fixture milik tes dibersihkan. Cache kompilasi sementara terpisah digunakan untuk menjaga ruang workspace.

## Pemisahan mandat protokol berikutnya

Paket ini adalah migrasi pembacaan pada kontrak live existing, bukan implementasi protokol baru. Mandat protokol v1 berikutnya dipisahkan setelah checkpoint aman: backend Rust langsung, endpoint/transport terpisah dari business/persistence, alur/menu/tombol/field/status/izin live tetap. Tidak ada sender/receiver write baru atau aktivasi lintas aplikasi dalam paket ini. Verifikasi batas DB melalui metadata aman dan pemeriksaan silang Jimmy/PadiFlow diperlukan sebelum perubahan write. Jangan menyatakan memo atau uji reader sebagai rilis protokol.
