# Antrean Partai kecil v1

Migrasi bertahap hanya untuk pembacaan `/timbangan/tiket?tab=partai`.
Truk, detail tiket, draf luring, alat timbang, dan seluruh penulis tetap Native.
Frontend memeriksa metadata pemilik/status IndexedDB existing secara read-only.
Jika ada draf/kiriman belum terkonfirmasi untuk akun aktif, atau pemeriksaan
penyimpanan tidak dapat dipastikan, seluruh layar kembali ke Native dengan
`mode=native`, bukan menyembunyikan pekerjaan atau menjalankan penulis baru.
Tidak membuat/upgrade/mengubah database browser. Layar fallback tersebut tetap
memakai pengelola draf/UI legacy, tetapi batas server10/20/50/100 tetap
dihormati dan tersedia di bawah daftar. Pemuatan saat scroll adalah perilaku
layar React; jalur kerja luring sementara memakai navigasi halaman Native.
Satu service Railway existing mengemas frontend dan backend yang dibangun
mandiri. Tidak ada tabel, migrasi, dual-write, atau pool tambahan.

Frontend `frontend`: React/TypeScript, Router, TanStack Query,
React Hook Form, Bootstrap/React-Bootstrap, Sass, Vite. npm lock wajib.
Identitas diperiksa tiap15detik selama tab terlihat; penanda keadaan kanonis
ditanam sebelum pembacaan data pertama. Satu timer melakukan GET konteks dan GET penanda (maksimal8 HTTP per menit
per tab terlihat); daftar data tidak diunduh ulang jika belum diperlukan.
Penanda setelah-data tidak dianggap bukti bahwa data sudah mutakhir.
`npm ci`, `npm run check:types`, `npm test`, `npm run build`.
Kontrak `contracts/openapi/antrean-v1.json` OpenAPI 3.1 menghasilkan
`frontend/src/api/generated.ts`; jangan mengedit tipe itu sendiri.

Backend Laravel Rust `backend/src` mempunyai presentation
(endpoint/controller), business (use case/service/kontrak repository), dan
persistence (repository/DAO). Business tidak menerima HTTP, ORM atau koneksi.
`app/timbangan/antrean` adalah gateway kompatibilitas terpisah tiga lapis:
autentikasi produk/perusahaan/sesi kanonis, katalog master kanonis, dan
pembaca cadangan. Ini belum migrasi autentikasi atau seluruh Antrean ke Rust.

GET `/timbangan/api/v1/antrean/konteks` memvalidasi sesi dan mengembalikan
nama/navigasi yang diizinkan serta scope sesi opaque. GET `/partai`
menerima `q`, `batas` 10/20/50/100 (bawaan20), dan `halaman` mulai1.
Header `X-TeraFlow-Scope` menolak sesi berganti dengan409 sebelum data.
401/403/422/503 dibedakan dari hasil kosong. Respons no-store; tidak ada
cache data operasional di localStorage, IndexedDB, atau service worker.

Rust membaca Partai aktif/terbuka, urutan waktu pertama lalu ID.
Hitungan dan halaman satu snapshot PostgreSQL READ ONLY/REPEATABLE READ.
Snapshot itu hanya satu permintaan, bukan antarhalaman; perubahan di antara
batch menawarkan refresh dan ID ganda tidak ditambahkan lagi. Katalog nama
selalu dibaca lewat layanan kanonis pada permintaan yang sama, bukan
snapshot aturan saat transaksi disimpan. Pencarian dan konteks pengiriman,
snapshot, lintasan transfer, perubahan sumber aturan, kegagalan/timeout
memakai pembaca Native utuh. Tidak ada baris yang dibuang agar tampak didukung.
Header `X-TeraFlow-Antrean-Reader` menyatakan reader aktual.
Native fallback juga memakai snapshot read-only per permintaan pada PostgreSQL;
legacy HTML #35 sebelumnya memakai READ COMMITTED. Uji konkurensi terarah
memeriksa kontrak baru ini, tanpa mengklaim HTML lama bersifat atomik.

Pool Laravel maksimal2 per worker, acquire750ms, statement2detik.
Reader Riwayat/Acuan/Master lama memakai pool yang sama melalui adapter
native_pool, dengan query dan isolation lama dipertahankan. Anak Rust tetap
satu per worker. Tidak menambahkan koneksi di samping batas sebelumnya.

Desktop navigasi halaman; HP meminta batch berikut saat scroll. Pilihan ukuran
ada di bawah daftar. Filter/ukuran mereset halaman, Back/refresh/tautan Kembali
mempertahankan filter/halaman/identitas kartu. Sebelum membuka detail, URL
entri asal menyimpan batch kartu terpilih. Browser Back membaca batch itu
saja; tombol Lihat dari awal tersedia bila kembali ke batch lanjutan. Data baru ditawarkan sebagai
refresh agar sasaran ketukan tidak berpindah. Tema memakai preferensi perangkat
lama. Bobot wire mempertahankan tiga desimal database; label kg dua desimal,
tanpa mengubah nilai input/penulis/perhitungan timbangan.

Rollback: `TERAFLOW_RUST_ANTREAN=0` memakai pembaca JSON Native;
`TERAFLOW_REACT_ANTREAN=0` kembali ke HTML lama. Rollback deployment #35 tidak
memerlukan downgrade skema. Rehearsal source-rebuild baseline dibedakan dari
image produksi historis; status retained rollback Railway diverifikasi terpisah.
Jangan mengubah konfigurasi produksi untuk smoke jika tidak diperlukan.

QA terarah manual `uji.yml`, cakupan `antrean-baca`, hanya satu job modul,
bukan CI penuh. PostgreSQL18.6 sintetis dua perusahaan, tiga peran,
kontrak/paritas, batas akses, koreksi sintetis di antara tahap baca,
fallback/recovery, image Linux, Chromium/WebKit320/390/1440, dan benchmark
kontrak JSON20 baris yang sama. Fixture hanya loopback uji_* dan dibersihkan
melalui receipt pemilik. Angka SQLite kecil bukan hasil PostgreSQL/produksi;
p95/p99 sintetis tidak menyatakan kapasitas jutaan arsip. Hasil final dan SHA
harus dilampirkan setelah job exact selesai, bukan ditulis seolah sudah lulus.

## Susunan direktori target

Frontend mandiri berada di `frontend/src/app`, `frontend/src/features/antrean`,
`frontend/src/api` dan `frontend/src/styles`. OpenAPI berada di
`contracts/openapi/antrean-v1.json`. Tipe klien dibangkitkan dari satu kontrak itu.
Backend baru dibangun dari `backend/Cargo.toml`, dengan composition root
`backend/src/bootstrap`, endpoint/controller, use case/service, model/port,
repository/DAO pada direktori lapisan masing-masing. Controller tidak
mengimpor implementasi repository; bootstrap memasangkannya ke use case.

Modul pembaca #35 tetap disimpan satu kali di `rust-reader/src` dan dirujuk
oleh composition root backend; tidak ada salinan aturan lama, proses baru,
atau pool kedua. Image membangun satu binary melalui manifest backend;
manifest legacy dipertahankan untuk kompatibilitas sumber lama. Ini migrasi
Antrean saja, bukan pernyataan seluruh TeraFlow sudah berpindah struktur.

Navigasi halaman dilakukan tanpa transition tertunda: setelah URL berubah,
kartu halaman lama hilang sampai halaman yang diminta tersedia. Identitas
halaman hasil diuji terpisah dari jumlah kartu sebelum membuka detail/Back.
