# ADR-006: Rekap baca — React dan Laravel for Rust

Status: kandidat; belum dirilis. Baseline TeraFlow v139 / #40
`c40cb257746b99d69fed2da21f2ab07e313a356d`.

## Batas irisan

Tab Rekap pada `/timbangan/laporan` memakai frontend React/TypeScript mandiri.
Ringkasan periode dan jumlah lembar terbuka memakai Laravel for Rust 0.2.0,
Cargo terkunci, pool yang sudah ada maksimal dua koneksi per worker. Controller
memanggil use case, repository mengakses DAO; modul presentation, business,
persistence dipisah fisik di `backend/src`. Gateway kompatibilitas Python juga
memisahkan ketiga lapisan. Identitas, hak Admin dan company/ruang tetap diperiksa
kanonis pada setiap permintaan. Petugas tetap tidak berhak membaca laporan.

Kontrak OpenAPI 3.1 `contracts/openapi/rekap-v1.json` menghasilkan tipe TS.
Context, summary dan halaman selisih adalah tiga GET tanpa cache data bisnis.
Frontend mengatur tampilan/interaksi; perhitungan dan validasi tetap di server.

Daftar selisih memakai pembaca kanonis Native dengan total dan daftar dalam
satu transaksi REPEATABLE READ/READ ONLY. Ukuran server 10/20/50/100, bawaan20;
desktop berpindah halaman, HP meminta satu kelompok berikut setelah scroll.
Tanggal+ID tetap urutan kanonis. Pencarian baru tidak ditambahkan karena laporan
lama hanya memakai periode dan status kontrol yang ditentukan server.
Tab Pemeriksaan/Pemantauan, CSV, semua penulis/perangkat/cetak tetap Native.
CSV mempertahankan filter periode dan batas 10.000 existing; ukuran daftar
tidak menyaring atau memperluas ekspor. Ini bukan migrasi seluruh laporan,
seluruh Antrean, autentikasi, atau penulis ke Rust.

## Semantik dan pemulihan

Aktivitas mengikuti rentang hari inklusif. Tanggal rusak mengembalikan kedua
batas ke default 31hari; rentang terbalik tetap kosong sebagaimana Native.
AKTIF saja masuk aktivitas/selisih. Masuk mencakup RETUR_MASUK, keluar mencakup
RETUR_KELUAR; jasa timbang/transfer tidak masuk kedua berat. Semua status wajib
periksa berasal dari layanan kanonis yang hash sumbernya diperiksa.

Ada dua hitungan pemeriksaan yang sengaja berbeda: ringkasan lama menghitung
DIBUKA tanpa join, sedangkan badge tugas menghitung status selain SELESAI dengan
join tiket, semua tanggal, termasuk VOID/angka yang sudah dikoreksi. Jangan
menyamakan, DISTINCT, atau memfilter keduanya dengan periode. NUMERIC dijumlah
di PostgreSQL dan dikirim sebagai desimal tiga digit; label kg dua digit.
Jika hasil sangat besar berbeda dari konversi float presentasi Native lama,
gateway kembali ke pembaca kanonis, tanpa mengubah angka atau histori tersimpan.

Ringkasan dan daftar adalah permintaan terpisah, bukan janji snapshot atomik
lintas permintaan. SSE penanda lama mendeteksi pembaruan dan menawarkan refresh;
perbedaan total antarbaca menghentikan penambahan otomatis sampai refresh.
Tiket tidak berpindah diam-diam ketika pengguna sedang membaca. Pemeriksaan
sesi rutin tidak memuat ulang ringkasan/halaman yang telah dibaca atau melepas
kartu; snapshot baru diambil saat pengguna menyetujui refresh atau mengubah filter. Saat latar
belakang/restore, data disembunyikan sampai sesi diperiksa lagi. Sesi scope
berbeda ditolak409; kedaluwarsa401 dan hak dicabut403 tidak menampilkan data
sebelumnya. Read gagal503 bukan ringkasan nol. Hasil lama yang dibatalkan tidak
menggantikan permintaan baru. Link rincian mempertahankan periode, ukuran,
halaman dan posisi Kembali. Draft/kiriman luring lama tetap dimiliki runtime
Native; jika masih ada, seluruh halaman kembali ke mode Native tanpa mengubah
penyimpanan perangkat.
Mode Native mempertahankan preview lama hingga20 baris; jangan menyebut mode
cadangan itu sudah mempunyai seluruh kontrol pagination React. Kegagalan
reader Rust saja tetap memakai API Native di React dengan pagination server.

`TERAFLOW_REACT_REKAP=0` mengembalikan halaman Native;
`TERAFLOW_RUST_REKAP=0`, reader mati, sumber berubah, atau periode tidak
didukung memakai ringkasan Native. Flag global reader tetap dihormati. Tidak
ada pool, layanan Railway, skema, permission, indeks atau worker baru.
Jalur TLS/registri/proteksi branch tidak dilonggarkan.

## Bukti dan gerbang

Fixture PostgreSQL18.6 memakai urutan migrasi resmi PF+TF dan dua perusahaan.
Enam rentang per perusahaan membandingkan JSON Native/Rust, ukuran10/20/50/100,
NULL/VOID/retur/transfer, status lembar lain, enam GETbersamaan, pool<=2,
revokasi/scope/tenant/path/expiry, reader mati/pulih, CSV, serta snapshot tabel
sebelum/sesudah GET diuji. Perubahan commit lembar sintetis dibaca ulang dan
dibandingkan; fixture milik fase dibersihkan. Tidak ada transaksi produksi.

Chromium dan WebKit HP/desktop memakai context sintetis. Profil injeksi503
memblokir worker hanya agar HTTPfault dapat dikendalikan; profil normal tetap
memakai PWA worker. Jangan menganggap injeksi yang tidak mencapai halaman
sebagai kegagalan aplikasi atau sebagai PASS. WebKit macOS26.0 lokal memakai
runtime uji terpisah yang kompatibel; bukan bukti Safari/perangkat fisik.

Pengukuran membandingkan GET summary yang payload dan autentikasinya sama,
63 tiket sintetis, ABBA n100/varian pada31/365hari, satu pembaca. SQL server
parse/bind/execute dan jumlah statement dipisah dari HTTP/gateway; marker di
luar timer. Ini tidak mengukur seluruh HTML/React first paint, arsip besar,
kapasitas produksi, CPU Rust atau storage produksi. Timing lokal bukan janji
percepatan umum. Tidak membuka prototipe optimasi/readmodel Rekap yang ditahan.

Profil manual `uji.yml`, `cakupan=rekap-baca`, menyiapkan exact image Linuxamd64,
dua perusahaan/browser, startup baseline→candidate→baseline dan feature/reader
off. Profil lainnya tidak dijalankan; bukan CI penuh. Bukti source-rebuild
rollback dibedakan dari image produksi historis. Rilis memerlukan QA exact,
izin PR publik khusus kandidat ini, required checks, promosi resmi, Railway
SUCCESS, health/aset/source/rute reader serta rollback #40 yang tersedia.
Image CI dan Railway dibangun terpisah; jangan menganggap hash binary identik.

Dampak Website: Rekap frontend dan pilihan ukuran daftar dapat memengaruhi
Panduan, Pembaruan, dan Contoh ID/EN. Enam pemeriksaan ditangani pemilik Website
setelah live; tidak menugaskan atau menerbitkan dari kandidat ini.
