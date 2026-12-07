# Riwayat TeraFlow — Laravel for Rust

Framework resmi `laravel-rust = 0.2.0`, dikelola Cargo dengan `Cargo.lock`.
`Application::configure`, router, Request/Response dan akses PostgreSQL berasal
dari framework itu. Ini bukan layanan Rust generik pengganti Laravel.

Tahap ini memindahkan **pembacaan data satu halaman Riwayat**: total terfilter,
baris terbatas, langkah timbang, ringkasan pengiriman hidup, pemeriksaan dan
master jenis. PostgreSQL tetap satu sumber; tidak ada dual-write, model stok,
migrasi atau penulis baru. Cookie, pemeriksaan akun/produk/ruang, filter kanonis,
HTML, navigasi serta seluruh tindakan timbang/koreksi/batal tetap native.

URL operator tetap `/timbangan/transaksi`. Sesudah autentikasi native, satu
permintaan bertanda tangan menuju router Laravel Rust di loopback mengambil
seluruh data halaman langsung dari PostgreSQL. Tidak ada RPC per query atau
intersepsi SQL generik. Kontrak internal v1 ada di `openapi.json`.

## Batas operasional

- Satu proses anak per worker native, port loopback sementara, nonce kesiapan
  mengikat proses yang benar. Pool PostgreSQL maksimal **2 per worker**,
  acquire timeout 750 ms, statement timeout 2 detik, deadline baca 3 detik.
- Transaksi PostgreSQL `READ COMMITTED, READ ONLY`; snapshot tiap statement
  mengikuti native. Count dan daftar tidak dijanjikan atomik. Tidak ada cache
  hasil lintas permintaan. Batas perusahaan/ruang diperiksa lagi pada DB.
- Proof HMAC TTL 2 detik hanya dibuat setelah sesi native diperiksa. Proof
  salah/luwarsa atau ruang/role berbeda ditolak. Tidak ada endpoint Rust yang
  diteruskan ke jaringan publik dan tidak ada SQL yang diterima dari request.
- Sesi native yang sudah punya transaksi/perubahan, isolasi lain, filter
  yang tidak didukung atau tanggal infinity tetap dibaca native. Data tidak
  lengkap, timeout, kegagalan anak maupun JSON tak sah juga memakai native;
  kegagalan bukan hasil kosong.
- `X-TeraFlow-Riwayat-Reader` menyebut `laravel-rust` hanya setelah payload
  valid terpasang; selain itu `native`. Header bukan klaim seluruh aplikasi
  sudah memakai Rust. Kematian anak memakai fallback sampai startup berikut.

## Build, tes dan pemulihan

`cargo build --locked --release` dari direktori ini; Dockerfile membangun
binary Linux amd64 dalam image Rust resmi yang dipin digest. Tidak ada layanan
Railway tambahan. ENTRYPOINT dan pemeriksaan rantai migrasi existing utuh.

Workflow `uji-rust-riwayat.yml` hanya menguji jalur ini, bukan CI penuh. Ia
membangun image tanpa publikasi, memakai dua database PostgreSQL sintetis,
memeriksa HTML/peran/filter/halaman, kegagalan/revokasi, perubahan serentak,
Chromium/WebKit, startup serta rollback, lalu benchmark sintetis berpasangan.
Sumber PadiFlow pasangan dipin; database wajib loopback `uji_rust_*` kosong.
Seed menolak dijalankan ulang. Direktori `private` tidak masuk artefak.

Mode native bisa dipilih dengan `TERAFLOW_RUST_RIWAYAT=0`, lalu restart melalui
jalur rilis existing. Kode native lama tetap ada. Rollback kode juga dapat
memakai deployment Railway sebelumnya tanpa downgrade skema. Uji image
baseline di CI adalah **rebuild sumber 29821ee**, bukan klaim memiliki image
Railway asli. Promosi tetap menunggu gerbang exact kandidat dan kemampuan
rollback resmi yang diverifikasi.

Benchmark melaporkan p50/p95/p99 dan ukuran sampel secara terpisah dari hasil
produksi. Runtime lebih lambat tidak otomatis menggagalkan tahap migrasi;
paritas, akses, kestabilan dan pemulihan tetap wajib. Tidak ada janji semua
modul atau frontend sudah dimigrasikan. Dampak Website dicatat terpisah;
workflow ini tidak menerbitkan Website atau mengubah Console.
