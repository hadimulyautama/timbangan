# HTML mandiri: Titipan tanpa pesanan dan Transfer manual

Paket ini menutup dua alur dari enam HTML standar yang masih Native pada #101: Titipan Dua Kali tanpa pesanan dan Transfer Internal manual G1→G2 tanpa tautan PK. Keduanya memakai unit Rust pertama/lanjutan existing, transaksi identitas dan nomor existing, serta receipt/snapshot HTML yang sama. Retur tertaut, Pengiriman dan Transfer PK tidak dimasukkan. React, template HTML, luring.js, perangkat dan kalkulasi tidak diubah.

## Batas yang dibuktikan

Titipan: GABAH_BASAH, GABAH_KERING, BERAS_PK, BERAS_MASUK yang boleh_jasa, MASUK/DUA_KALI, jasa=true, pelanggan tersimpan, tanpa supplier/jasa_id/pihak free-text atau pointer integrasi. Pelanggan adalah pemilik; proses tetap pelanggan, bukan pabrik. Form memang menawarkan pesanan, tetapi pilihan order nonkosong tetap Native existing dan tidak masuk writer baru. Empat jenis ditentukan dari gate source, bukan menciptakan jenis hasil samping jasa.

Transfer: TRANSFER/DUA_KALI manual, lintasan master sah versi1, asal/tujuan tenant yang diizinkan, tujuan gudang atau silo yang sudah ditawarkan, tanpa pemilik/supplier/order/PK/pengiriman. Label dan snapshot lintasan dipertahankan. Proses tetap internal/pabrik; bukan realisasi stok atau penyelesaian perjalanan PadiFlow. Guard yang memilih jalur tertaut diuji sebelum RPC, tanpa menjalankan writer integrasi.

Nomor, master sopir/kendaraan, tiket, muatan, audit, proses dan receipt tetap atomik. Alias hanya yang terkonfirmasi dan dipilih operator. Retry sama satu tiket/audit per intent; dua descriptor niat berbeda yang disiapkan sebelum commit tetap dua tiket/nomor, satu master bersama dan tidak ada tiket ketiga saat diulang. Hasil ukur pertama/tara/snapshot tidak diganti oleh Simpan kedua atau replay.

Titipan mempertahankan pemeriksaan kanonis bila ambang terlewati. Audit PEMERIKSAAN_DIBUKA berada pada entitas pemeriksaan; itu audit tambahan yang memang diwajibkan Native, bukan audit transaksi ganda. Transfer mempertahankan TANPA_KONTROL dan arti berat fisik.

## Negosiasi dan lantai rollback

TERAFLOW_RUST_PLAIN_MANDIRI default1, TERAFLOW_NATIVE_PLAIN_MANDIRI_RECEIPT default1. Capability first_jasa_plain_v1, first_transfer_plain_v1, second_jasa_plain_v1 dan second_transfer_plain_v1 menambah negosiasi pada flag unit/identitas existing. Marker plain_mandiri bernilai jasa atau transfer hanya diterima queued=false, terpisah dari plain reguler/Bebas dan dari keluarga lain. Header health X-TeraFlow-Plain-Mandiri-Writer serta X-TeraFlow-Native-Plain-Mandiri-Receipt melaporkan kesiapan.

Native memakai _entry(...,family=...) dan kepemilikan unit internal request.state yang sudah ada di101; pembungkus lain tidak membuat klaim kedua. Fresh auth, snapshot proof, receipt owner/path/payload dan lock tetap diperiksa. Receipt pending milik request lain ditahan. Flag/capability belum siap memilih Native kompatibel sebelum RPC. Sesudah dispatch ambigu, jangan fallback ke writer lain atau membuat key pengganti.

Rollback penulisan pasangan HTML harus menggunakan kode/image kompatibel paket ini dengan flag Rust0, mempertahankan receipt/skema0052/data. Flag Native0 adalah replay-only. Source/image101 mengabaikan receipt HTML pasangan ini, sehingga bukan rollback aman untuk menulis Titipan/Transfer HTML setelah mode baru aktif. Native saat sidecar mati dibuktikan dapat replay hasil Rust, menulis intent baru, lalu dibaca kembali oleh Rust.

Lantai Bebas yang diperkenalkan101 dipertahankan dan diuji: receipt Bebas hasil Native current dapat dibaca ulang source101. Source100 tetap bukan rollback writer HTML Bebas. Tidak ada penghapusan fallback, migrasi/skema turun atau backfill.

## UUID dan tab lama

First legacy101 dengan kunci_kiriman yang sah memakai comparator Native asli dan dapat memperoleh receipt tanpa pengukuran/audit baru. UUID itu tidak diganti. Draf lama belum pernah menyimpan berat kedua dan tanpa proof boleh memulai receipt. Bila sudah ada angka kedua tetapi receipt/proof pengiriman lama tidak dapat dibuktikan, tahan503 tanpa tombol retry buta, key/tiket pengganti atau receipt palsu. Form baru dengan proof hanya untuk aksi baru setelah pemeriksaan. Tanpa UUID/nonkanonis tetap Native legacy, tidak diklaim idempoten oleh paket ini.

Antrean existing tetap JSON. Dua browser tab exact101 (Titipan React1280 dan Transfer Native390) mengantre sebelum update, kemudian mengirim dalam origin/dokumen/key/payload/capture yang sama dan menyelesaikan satu tiket di Riwayat. No-JS390/1280 membuktikan HTML tidak dipaksa melalui antrean.

## Bukti dan batas

244 checkpoint sintetis pada dua perusahaan, termasuk21 prefix identik yang dipakai ulang, dan83 tes library Rust lokal. Parity seluruh empat komoditas Titipan, Transfer gudang/silo, stored/new/alias/vehicle opsional, first/draft/final, kontrol/pemeriksaan, dua intent/retry/paralel, ACK Rust dan Native, rollback atomik, tenant/role/stale alias/lintasan, source101/UUID lama, flag/backend/pending, regresi lantai Bebas, UI dan antrean lama. Tabel stock/order/receipt PadiFlow invariant dan callback tulis PadiFlow dilarang dalam fixture.

Fixture hanya loopback disposable dan dibersihkan. Tidak ada Save Beta/produksi, CI penuh, biaya/akses baru, uji alat/Safari/iPhone fisik atau perubahan kontrak bersama. Browser headless fungsional memakai reduced-motion existing, bukan bukti animasi perangkat nyata.
