# Timbang pertama Barang Masuk melalui antrean

Cakupan awal #83 menerima satu timbang pertama DUA_KALI reguler untuk GABAH_BASAH,
GABAH_KERING, BERAS_PK, BROKEN_MASUK dan BERAS_MASUK. Pemasok aktif harus
tersimpan dan lolos pemeriksaan Native/Kledo; kendaraan harus sudah ada dan
nama sopir harus persis nama utama yang tersimpan, tanpa alias.

Formulir, pembacaan alat, antrean perangkat, kalkulasi, validasi dan otorisasi
backend tetap memakai kontrak yang sama. Snapshot preflight Native ditandatangani
untuk satu RPC lokal `/api/v1/barang-masuk/simpan-pertama`. Rust memeriksa kembali
perusahaan, akses, pemasok, jenis, kendaraan, sopir/alias, konfigurasi, katalog
Broken dan hari/perangkat penomoran sebelum menulis. Perubahan selama preflight
ditolak tanpa unit parsial; operator memeriksa isian dan memakai kunci asal.

Satu transaksi PostgreSQL menyimpan tiket TERBUKA, satu muatan, satu audit
SIMPAN_TIMBANG_1, proses terpadu dan receipt antrean. Nomor MSK menggunakan lock
counter yang sama dengan Native dan Partai. Timbang kedua/finalisasi tetap
menggunakan penulis yang sudah ada. Tidak membuat baris penimbangan Partai,
hasil akhir, posting stok, pesanan, inspeksi atau callback/receipt PadiFlow.

Satu UUID formulir adalah satu intent. Retry/paralel identik membaca receipt
kanonis; isi berubah pada kunci sama ditolak. Dua formulir sah dengan detail
sama tetap dua tiket dan dua nomor. Lock receipt lalu lock kunci timbang pertama
mengikuti Native; jika Native menang setelah preflight, queued receipt dapat
dibaca, atau plain Native menyebabkan konflik dan retry comparator Native.
Tidak ada fallback tulis setelah POST Rust berstatus tidak pasti: tampil 503,
lalu periksa/kirim ulang dengan kunci yang sama. Replay awal tidak membuka lagi
tiket yang kemudian sudah selesai dan tidak mengganti hasil timbang aslinya.

Gate `TERAFLOW_RUST_TIMBANG_PERTAMA_MASUK` default 1 membutuhkan kapabilitas
`first_regular_incoming_v1`. Flag off atau binary lama memilih Native sebelum
POST; backend juga menolak unit baru saat flag off. Receipt yang telah ada tetap
dapat dibaca/retry. Source/binary #82 dapat membaca tiket baru dan replay receipt
baru; tidak ada migrasi atau penurunan skema, perubahan storage perangkat, atau
pembuatan UUID pengganti. Header health `X-TeraFlow-First-Incoming-Writer`
menunjukkan kesiapan runtime, bukan bukti transaksi produksi.

Masih Native sebelum dispatch: kendaraan/sopir baru, alias, pemasok bebas,
Jasa/Titipan, komoditas di luar cakupan aktif di dokumen ini, no-queue dan relasi di luar scope. Mode
SEKALI/BEBAS, Partai, pengiriman, retur, transfer dan kontrak siklus bersama tidak
diubah. Simpan sementara tanpa berat baru bukan target paket ini.

Validasi memakai fixture PostgreSQL dua perusahaan dan browser lokal Native/React
390/1280, termasuk pilih komoditas → Simpan → Detail → Tiket Aktif → timbang
kedua → Selesai → Riwayat, ACK hilang, antrean #82 dalam tab sama setelah update,
retry/paralel, intent berbeda, fault cargo/audit dan perubahan master/akses.
Bukti identik penulis lain digunakan kembali. Tidak menguji Simpan pada data
Beta/produksi, timbangan/printer/iPhone fisik, atau menjalankan CI penuh.

## Hasil samping aktif — perluasan sesudah #83

Unit timbang pertama yang sama menerima MASUK reguler DUA_KALI melalui antrean
untuk MENIR_MASUK, BEKATUL_MASUK, REJECT_MASUK dan HS_[A-F0-9]{15}_MASUK.
Pemasok/kendaraan/nama utama sopir tetap harus tersimpan seperti #83. Katalog
bersama harus sah dan aktif menurut helper Native. Tidak menambah master atau
mengubah aplikasi PadiFlow. Nama/bentuk dibaca dari katalog; rumus/tara/angka
fisik mengikuti Native dan snapshot tiket.

Gate tambahan `first_regular_external_v1` dan flag independen
`TERAFLOW_RUST_TIMBANG_PERTAMA_HASIL_SAMPING` default1 memerlukan gate dasar
first_regular_incoming_v1. Header health X-TeraFlow-First-External-Writer dan
header respons yang sama menandai scope ini. Tidak menambah endpoint, pool,
penomoran, unit SQL tulis, skema, UI, perangkat atau storage antrean.

Jenis virtual boleh tidak memiliki baris timbangan_jenis. Snapshotnya null,
bukan baris master rekaan; bila override muncul/hilang selama preflight,
perubahan ditolak. Katalog seluruhnya dibandingkan kembali di bawah lock baca
bersama yang sama dengan Native, termasuk nama, bentuk dan aktif. Katalog
berubah setelah tiket dibuat tidak mengganti snapshot atau hasil fisik lama.
Simpan sementara dan Selesai telah didukung writer timbang kedua generik;
keduanya dipakai kembali, bukan dibuat penulis baru.

Karung dan curah mengikuti aturan masing-masing. UI curah tidak meminta jumlah
karung/tara per karung; finalisasi tetap sah tanpa karung bila snapshot curah.
Tiket karung mempertahankan kewajiban karung pada finalisasi. Tidak memaksakan
aturan curah pada tiket karung atau mengubah nota menjadi angka alat.

Satu intent membuat satu tiket terbuka, satu audit dan satu receipt. Aksi
sementara/final berikutnya memakai intent tersendiri pada tiket/nomor yang
sama. Retry/ACK hilang tidak membuat tiket/baris/audit baru. Audit pemeriksaan
lokal bila diwajibkan Native tetap terpisah dari audit transaksi, tanpa posting
stok/pesanan/receipt PadiFlow. No-queue, Jasa/Titipan, Partai, arah lain,
master baru/alias dan relasi tertaut tetap pada batas Native sebelumnya.

Flag/cap lama memilih Native sebelum POST. Setelah POST tidak ada fallback
atau UUID pengganti. Backend mengecek flag setelah receipt existing; flag off
membatalkan unit baru tanpa nomor/receipt parsial. Source/binary #83 membaca
ulang receipt hasil samping dan dapat melayani antrean lama. Tidak ada downgrade
skema saat rollback.

Delta runner `UJI_SAVE_ENTRY=first_external_entry.py`: transactions, gates,
browser dan recovery. Fixture PostgreSQL dua perusahaan mencakup kelima jenis
pada dua bentuk, paritas Native, angka mentah/desimal, tiga aksi hingga akhir,
snapshot katalog lama, nomor/intent, retry/paralel/ACK, fault cargo/audit,
aktif/katalog/override stale, scope aktor/perusahaan dan rollback #83. UI
Native/React390/1280 memakai pilihan komoditas sampai Detail/Riwayat; antrean
exact #83 dikirim dari origin/tab/dokumen/kunci yang sama setelah update.
Source/binary fixture lokal di tools/native83 dan tools/release83-reader tidak
termasuk publikasi. Seluruh transaksi sintetis terisolasi dan dibersihkan;
bukti penulis lama yang identik digunakan kembali, bukan CI penuh atau Simpan
Beta/produksi. Alat/printer/iPhone fisik tidak diklaim telah diuji.
