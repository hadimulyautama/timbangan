# Riwayat TeraFlow — Laravel for Rust

Framework resmi `laravel-rust = 0.2.0`, dikelola Cargo dengan `Cargo.lock`.
`Application::configure`, router, Request/Response dan akses PostgreSQL berasal
dari framework itu. Ini bukan layanan Rust generik pengganti Laravel.

Tahap baca awal memindahkan **pembacaan data satu halaman Riwayat**: total terfilter,
baris terbatas, langkah timbang, ringkasan pengiriman hidup, pemeriksaan dan
master jenis. PostgreSQL tetap satu sumber; tidak ada dual-write, model stok,
migrasi atau penulis baru. Cookie, pemeriksaan akun/produk/ruang, filter kanonis,
HTML, navigasi serta seluruh tindakan timbang/koreksi/batal tetap native.

URL operator tetap `/timbangan/transaksi`. Sesudah autentikasi native, satu
permintaan bertanda tangan menuju router Laravel Rust di loopback mengambil
seluruh data halaman langsung dari PostgreSQL. Tidak ada RPC per query atau
intersepsi SQL generik. Kontrak internal v1 ada di `../contracts/openapi/riwayat-internal-v1.json`.

Pengecualian tulis terbatas kini tersedia untuk Simpan timbang kedua Barang
Masuk reguler. Lihat [kontrak penulis](timbang-kedua-write-rust.md):
rumus/sesi/antrean tetap kanonis, satu transaksi Rust mengesahkan tiket dan
receipt. Tidak ada fallback writer setelah hasil POST ambigu. Batas READ ONLY
di bawah berlaku pada pembaca; pool tetap sama dan hanya unit tulis tersebut
meminta READ WRITE secara eksplisit.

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

## Tahap Acuan nama

`GET /timbangan/acuan` sekarang juga dapat membaca seluruh empat kelompok
nama melalui router Laravel for Rust `/api/v1/acuan`, langsung ke PostgreSQL.
Ia memakai **proses dan pool yang sama**, tidak menambah batas dua koneksi.
Cookie, validasi akun/perusahaan, cap waktu `pukul`, JavaScript dan tampilan
luring tetap native. Tidak ada tiket atau angka timbang pada kontrak ini.
Pelanggan nonaktif tetap termasuk, pemasok nonaktif dan data soft-delete
mengikuti filter lama. Nama jenis lokal/virtual mengikuti master dan lock baca
kanonis; nama baru selalu dibaca lagi pada permintaan berikutnya.

`TERAFLOW_RUST_ACUAN=0` mengembalikan hanya Acuan ke native, tanpa mematikan
Riwayat. Flag global `TERAFLOW_RUST_RIWAYAT=0` tetap mematikan proses bersama.
`X-TeraFlow-Acuan-Reader` menunjukkan pembaca yang benar-benar menghasilkan
payload valid. Workflow `uji-rust-acuan.yml` menguji dua perusahaan sintetis,
regresi Riwayat yang berbagi pool/proof, browser, kegagalan dan empat siklus
image 43e9a44 → kandidat → 43e9a44 → kandidat dengan Acuan dimatikan. Image
baseline adalah rebuild sumber, bukan image produksi exact. Tidak ada migrasi.

## Tahap master operator

Lima GET (Beranda, pilihan arah, timbang pertama, jasa, dan partai baru)
menggunakan `/api/v1/master-penimbangan` untuk daftar jenis aktif/arsip,
aturan efektif, jenis jasa dan tara acuan. Pool/proses di atas dipakai kembali.
Satu SELECT katalog setelah shared advisory lock kanonis membaca master lokal
dan nama bersama pada snapshot statement yang sama. Definisi fallback virtual
diterima dari lima definisi native kanonis melalui proof bertanda tangan;
tidak ada seed aturan kedua. Semua penulis, snapshot tiket lama, validasi
final, frontend dan jalur perangkat tetap native tanpa perubahan.

`TERAFLOW_RUST_MASTER=0` memilih native untuk modul ini saja. Header
`X-TeraFlow-Master-Reader` menandai payload yang benar-benar dipakai. Sesi
dirty/transaksi terbuka, isolasi tidak diketahui, tabel kosong, respons tak
sah atau kegagalan child memakai seluruh pembaca native; bukan daftar kosong.
Kontrak OpenAPI internal bukan API publik atau klaim migrasi frontend React.

Workflow manual `uji.yml` dengan `cakupan=master-baca` hanya menjalankan
gerbang modul ini: dua perusahaan/tiga peran, kesetaraan metadata dan HTML,
lock/snapshot serentak, revokasi, pemulihan, image Linux, browser HP/desktop,
serta 2.000 GET sintetis berpasangan. Profil CI penuh sengaja tidak dijalankan.
Baseline image adalah rebuild sumber #34 `9ade5692`, bukan image historis
Railway. Tidak ada perubahan skema atau data produksi.

Probe internal `/api/v1/acuan/readiness` memerlukan nonce instance dan hanya
membaca metadata ruang serta `transaction_read_only`; ia tidak membaca nama
atau menerima identitas akun buatan. Probe ini untuk verifikasi operasional,
bukan pengganti smoke pengguna yang sudah login.
