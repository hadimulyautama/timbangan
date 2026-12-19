# Timbang pertama Barang Masuk melalui antrean

Penulis Rust menerima satu timbang pertama DUA_KALI reguler untuk GABAH_BASAH,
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
Jasa/Titipan, komoditas di luar daftar, no-queue dan relasi di luar scope. Mode
SEKALI/BEBAS, Partai, pengiriman, retur, transfer dan kontrak siklus bersama tidak
diubah. Simpan sementara tanpa berat baru bukan target paket ini.

Validasi memakai fixture PostgreSQL dua perusahaan dan browser lokal Native/React
390/1280, termasuk pilih komoditas → Simpan → Detail → Tiket Aktif → timbang
kedua → Selesai → Riwayat, ACK hilang, antrean #82 dalam tab sama setelah update,
retry/paralel, intent berbeda, fault cargo/audit dan perubahan master/akses.
Bukti identik penulis lain digunakan kembali. Tidak menguji Simpan pada data
Beta/produksi, timbangan/printer/iPhone fisik, atau menjalankan CI penuh.
