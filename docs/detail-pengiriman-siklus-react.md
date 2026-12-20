# Rincian Pengiriman bersiklus: pembaca React

Paket ini memindahkan tampilan rincian tiket Pengiriman bersiklus yang aktif dan selesai timbang, dengan snapshot muatan tersimpan. Backend memakai proyeksi **Native baca-saja**, bukan writer atau pembaca Rust baru. Guard sumber Rust lama tidak diubah.

## Batas dan arti angka

- Hasil fisik dan tara tetap angka tersimpan TeraFlow, tanpa hitung ulang dari PadiFlow.
- Muatan PadiFlow adalah acuan bobot normatif dari barang yang tercatat dimuat. Tampilan menunjukkan snapshot tersimpan, bukan jaminan muatan terbaru.
- Kelompok pelanggan adalah pembagian acuan; hasil fisik tetap satu pembacaan seluruh kendaraan.
- UUID siklus dan ID tiket kanonis ditampilkan bersama. Binding PadiFlow dan ACK acuan adalah dua status terpisah. ACK yang tidak cocok dengan revisi tiket sekarang tidak ditampilkan sebagai diterima.
- Selesai timbang atau ACK diterima tidak menyatakan stok atau seluruh pengiriman selesai.

## Alur baca dan otorisasi

Rute HTML memilih shell React hanya untuk kandidat aktif/selesai dengan snapshot dan tanpa pemeriksaan. GET `/timbangan/api/v1/detail-pengiriman-siklus?id=...` mempertahankan dependency akun, ruang perusahaan dan scope sesi yang sudah ada. Sesi diperiksa lagi setelah GET integrasi.

Pembacaan lokal memakai transaksi PostgreSQL `REPEATABLE READ, READ ONLY`, lalu transaksi ditutup sebelum GET binding melalui helper Native yang sama. Endpoint tidak mengirim ACK, tidak melakukan koreksi, tidak mencetak, dan tidak membuat receipt. Respons memakai `private, no-store` dan header `X-TeraFlow-Detail-Reader: native-readonly`.

Perbarui status baca hanya GET. Tindakan koreksi, cetak dan tindakan lain tetap melalui tautan rincian Native, dengan pemeriksaan izin pada rute pemiliknya. Kegagalan atau pencabutan akses PadiFlow membuat status binding belum dapat diperiksa, mengikuti Native; tidak menambah izin.

Tiket terbuka, ditutup paksa, VOID, tanpa snapshot, memiliki pemeriksaan, SQLite dan bentuk yang belum didukung tetap Native. Parameter `mode=native`, pesan pascatindakan, antrean lama dan fallback no-JS dipertahankan. Paket tidak menambahkan kewajiban tiket untuk barang keluar di bawah satu ton atau Transfer PK langsung.

## Aktivasi dan rollback

`TERAFLOW_REACT_DETAIL_SIKLUS=1` adalah default. Flag `0` mempertahankan rincian Native penuh; `/health` melaporkan `X-TeraFlow-Linked-Shipping-Detail: react-ready` atau `native` sesuai flag dan ketersediaan aset frontend. Tidak ada migrasi skema atau perubahan writer, callback, stok, perangkat maupun kontrak PadiFlow.

Rollback ke rilis TeraFlow #108 mengembalikan halaman Native untuk siklus tertaut. Skema, tiket, receipt dan audit tetap sama. Tab baru mendapatkan aset versi lama; tab kandidat yang masih terbuka tetap memiliki tautan Native dan menampilkan galat baca bila endpoint tidak lagi tersedia. Tidak ada kiriman mutasi dari komponen ini untuk diulang.

## Verifikasi terarah

Fixture PostgreSQL sintetis memakai sumber PadiFlow #188 dengan tree `e296a4e5461930716a5487abc35b828647ddd7a0`. Fixture pembaca membangun snapshot/receipt uji secara eksplisit; ini bukan bukti finalisasi writer baru. Pemeriksaan mencakup dua perusahaan, pembagian pelanggan, acuan 8/10 ton dengan hasil fisik tetap 8 ton, ACK pending/confirmed dan revisi yang tidak cocok, izin PadiFlow dicabut, tanpa sesi, scope berubah, status/fallback, serta seluruh tabel bisnis tidak berubah oleh pembacaan.

Browser Chromium pada lebar 390/1280 membuka rute detail normal dan menyegarkan melalui tombol operator; hanya GET, tidak ada galat halaman atau overflow. Unit frontend memeriksa pemisahan makna dan penolakan respons/identitas yang keliru. Pengujian ini tidak mengklaim iPhone fisik atau perangkat timbang telah diuji.

Cakupan standar mandiri tetap 20/20 writer dan keluarga formulir React yang sudah selesai; paket ini menambah satu pembaca integrasi tertaut. Finalisasi bersiklus dan bagian integrasi lain tetap Native sesuai inventaris.
