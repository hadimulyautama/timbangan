# ADR-004 — Baca Pemeriksaan selesai pada Detail Timbang Bebas

Baseline v137/#38 exact701d21d51f883d507c88cbfa7a690f0682b72c22. Kandidat satu irisan baca.

Pengiriman belum dipindah: pembacanya memadukan snapshot muatan, status PadiFlow, pengelompokan pelanggan dan tindakan. Integrasi tetap pada pemilik/handler lama; tidak menambahkan SQL Rust ke tabel PadiFlow.

V3 aditif mendukung satu lembar pemeriksaan SELESAI pada tiket BEBAS selesai timbang yang selain itu sudah didukung#38. Nol lembar tetap Detail biasa. Lebih dari satu lembar, status tak dikenal/terbuka, tiket belum selesai dan arah/integrasi lain kembali ke seluruh halaman Native. V1/V2 dan SQL lama tidak berubah. Protokol proof internal tetap1, pathv3 ditandatangani dan menolak replayv1/v2.

Field baru hanya id/status, kategori, resolusi, waktu tutup, dan penerima laporan yang sudah tampil pada template umum Native. Jangan menambahkan enam langkah atau aktor ke payload karena konteks BEBAS lama tidak menampilkannya. Label kategori memakai kamus Native, hasil tidak dikenal tetap terbaca tanpa menebak. Keterangan yang belum tercatat tetap nullable.

SQL v3 dan DAO Native memakai snapshot REPEATABLE READ READ ONLY untuk tiket/lembar. UI tidak menghitung ulang berat atau menyimpulkan kontrol/verifikasi dari status pemeriksaan. React mandiri dan kontrak OpenAPI3.1/tipeterbangkitkan; existing backend presentation→business use case→repository/DAO tetap tiga lapis fisik. Tidak ada layanan/pool baru, skema, hak, penulis, perangkat atau integrasi baru.

Form penutupan Admin dan semua tindakan tetap Native. PETUGAS tetap menunggu Admin; GET baru tidak menutup, mencetak atau menyimpan. Hash#pemeriksaan mendapat scroll/fokus sekali, bukan melompat ulang pada polling. Draf dan Kembali/filter mengikuti pembaca yang telah dirilis.

Rollback TERAFLOW_REACT_DETAIL_PEMERIKSAAN=0 kembali ke cakupanv2 sehingga tiket terkait Native, sementara Detail biasa tetap. TERAFLOW_RUST_DETAIL_PEMERIKSAAN=0 memakai DAO Nativev3. Flag global/truk lama tetap ditaati. Deployment#38 menjadi fallback resmi, latihan source-rebuild dicatat berbeda dari image produksi exact.

QA terarah: kontrak lama/baru, pembacaan dua perusahaan/tiga peran, raw guard field internal, status/duplikat/arah dan nulls, insert lembar baru saat baca berlangsung, revokasi/expiry/proof/pool/timeout/restart, lima siklus image, browser Chromium/WebKit320/390/1440 dari Riwayat ke Detail/Native/Back/retry/hash serta form Admin tanpa submit. Benchmark JSON sama pada PostgreSQL sintetis kecil; bukan klaim kapasitas produksi. Tidak CI penuh. Printer/perangkat/Safari fisik dan UI produksi bersesi dilaporkan bila belum diuji.

Website#36–38 tetap audit terpisah; dampak kandidat ini dicatat tanpa publikasi atau penugasan. Izin publik PR#38 tidak dipakai kembali.

Temuan browser: Riwayat memberi kembali#rh-tiket-id pada tiket mandiri selesai, sementara penyaring Detail lama menolak semua fragmen sehingga filter hilang. V3 meneruskan hanya jangkar rh-tiket yang persis sama dengan id tiket tervalidasi dan hanya di /timbangan/transaksi. Default pemanggil/v1/v2 tetap lama, fragmen asing/tiket lain/tujuan luar tetap ditolak. Uji HTTP dibuktikan gagal sebelum patch, lalu lulus bersama regresi lama; browser memeriksa href dan hasil Kembali.
