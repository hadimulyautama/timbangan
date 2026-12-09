# ADR-003 — Detail Truk Timbang Bebas baca-saja

Status kandidat. Baseline TeraFlow #37 v136 commit27daa9a.

Pindahkan hanya pembacaan DUA_KALI/SEKALI arah BEBAS yang tidak terikat pengiriman, PK, transfer atau pemeriksaan. Partai yang sudah dirilis tetap didukung. Truk Barang Masuk membaca penerimaan/QC PadiFlow melalui rincian_masuk; informasi itu dipertahankan dengan seluruh halaman Native, bukan dihilangkan dari DTO sederhana. Pengiriman/pemeriksaan dan semua penulis tetap Native.

Kontrak data v2 aditif di /timbangan/api/v2/detail dan OpenAPI3.1, tipe TS dihasilkan. V1 tetap Partai-only bagi bundle lama. Protokol bukti sesi internal masih versi1; path v1/v2 ditandatangani sehingga tidak bisa direplay lintas endpoint. Satu SQL proyeksi dengan cakupan internal boolean, satu pool yang sudah ada maksimal2 koneksi; tidak ada DSN/SQL/cakupan dari browser. Endpoint/controller → use case/port → repository/DAO secara fisik. Angka dikirim dari snapshot tersimpan tanpa menghitung ulang berat, tara atau persentase di frontend.

React menampilkan bacaan1/2 dari field resmi dan status; bacaan pertama truk bukan berat barang sementara. Perhitungan hanya bila snapshot selesai tersedia. Tombol melanjutkan/koreksi/tindakan/cetak menuju runtime Native yang memeriksa izin/versi saat aksi. Tidak memindahkan perangkat atau jalur Simpan. Draf/kiriman luring tetap utuh dan memilih Native lengkap.

Pemulihan terarah TERAFLOW_REACT_DETAIL_TRUK=0 membuat truk kembali ke halaman Native melalui V1; Partai tetap tersedia. TERAFLOW_RUST_DETAIL_TRUK=0 memakai pembaca Native bagi APIv2. Flag global Detail lama juga tetap berlaku. Source guard menahan migrasi bila domain Native berubah. Rollback deployment #37 disiapkan dan latihan source-rebuild diberi label terpisah dari image produksi.

QA: unit/kontrak, PostgreSQL sintetis dua perusahaan/tiga peran, klienV1, batas proof, snapshot saat pembatalan, lima siklus image/pemulihan, browser entry Riwayat halaman2 + Back/filter, Native timbang2, cetak/tindakan sebagai tautan tanpa memanggil printer/penulis, retry/sesi/draf, Chromium/WebKit HP/desktop. Bandingkan request setara/400sampel, pool dan rencana SQL; fixture kecil bukan bukti produksi atau arsip jutaan. Safari fisik/printer/UI produksi bersesi dilaporkan bila belum diuji. Tidak CI penuh.

Tidak ada schema, writer, izin, transaksi nyata atau layanan baru. Metadata publik PR baru harus melalui gerbangnya; izin #37 tidak digunakan kembali. Dampak Website Panduan/Pembaruan/contoh ID/EN dicatat terpisah melalui Jimmy, tanpa publikasi kandidat.

Temuan QA navigasi: Native timbang kedua mengabaikan filter Kembali. Perbaikan hanya GET untuk BEBAS dengan konteks baca eksplisit; tujuan dari helper whitelist dipakai HP/desktop/breadcrumb. Tanpa konteks dan arah lain tetap Tiket Aktif. Action/field POST dan penulis tidak diubah. Regresi tujuan eksternal/arah lain disertakan.
