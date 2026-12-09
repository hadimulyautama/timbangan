# ADR-002 — Rincian Partai baca-saja

Status: kandidat, belum dirilis. Basis #36 c782f05.

## Keputusan

Migrasikan hanya pembacaan rincian `/timbangan/transaksi/{id}` untuk Partai MASUK/BEBAS
tanpa snapshot integrasi, lintasan transfer, pengiriman PK atau pemeriksaan.
Rincian kompleks tetap halaman Native lengkap; halaman baru tidak meniru
integrasi yang belum dipindahkan. URL editor `/partai/{id}`, timbang kedua,
koreksi, pembatalan, cetak dan perangkat tetap milik runtime lama.

React mandiri mengambil REST v1 sesuai OpenAPI3.1; tipe TypeScript dihasilkan
dari kontrak. Endpoint Laravel Rust memakai controller → use case → trait
repository → DAO, satu binary/pool PostgreSQL yang sudah ada (maksimal dua
koneksi per worker). Bukti sesi/tenant singkat tetap diterbitkan adapter auth
kanonis, bukan cookie di browser atau DSN dari permintaan. DAO memakai satu
snapshot REPEATABLE READ READ ONLY untuk tiket dan seluruh rincian.

Angka hasil adalah snapshot tersimpan, dikirim sebagai string desimal dengan
presisi database; tidak menghitung ulang netto atau mengubah sejarah. UI
menyajikan kg dua desimal. Hak/lock tindakan memakai helper kanonis lama,
ditentukan ulang saat editor/POST dibuka, bukan dipercaya dari UI.

Pilihan yang ditolak: mengganti formulir tulis sekaligus, menyalin aturan
otorisasi/lock ke Rust, mengambil HTML ke React, atau membuat pool/layanan
baru. Lebih lambat dalam batas operasional diterima, tetap diukur jujur.

## Pemulihan dan batas

Flag `TERAFLOW_REACT_DETAIL=0` mengembalikan halaman HTML lama.
`TERAFLOW_RUST_DETAIL=0` mempertahankan React dengan pembacaan Native.
Sumber domain yang berubah/malformed/timeout memilih fallback kanonis utuh;
tidak mengembalikan nol. `mode=native` menyediakan jalan baca/tindakan lama.
Draf/kiriman perangkat yang belum selesai tetap memakai Native tanpa migrasi,
penghapusan atau kirim tersirat. Respons sensitif no-store; data cache dibuang
saat sesi/tenant berubah, halaman disembunyikan atau dipulihkan.

Tidak ada skema, penulis, izin atau layanan baru. Rilis/rollback deployment
#36 tetap harus diperiksa melalui gerbang resmi. Izin satu PR publik #36
sudah dipakai dan tidak berlaku bagi kandidat ini. Pemeriksaan Website
Panduan/Pembaruan/contoh ID/EN dilaporkan terpisah kepada pemiliknya.
