# Penulis timbang kedua

Satu unit kerja Laravel for Rust menyelesaikan tiket Barang Masuk reguler:
MASUK, DUA_KALI, nonjasa/nonpartai, pelanggan/jasa/batch kosong, tanpa snapshot
pengiriman, pengiriman PK, lintasan transfer, atau binding siklus. Aturan
snapshot wajib tersedia. Jam mundur khusus Admin tetap Native. Simpan sementara
melalui antrean Native/React memakai unit kerja yang sama dengan mode terpisah;
HTML tanpa header antrean tetap Native.

Sesi, izin produk/perusahaan, parser formulir, pembacaan alat dan antrean luring
masih Native. Mesin hitung `logic.hitung` tetap kanonis. Native menyiapkan rencana
pada snapshot REPEATABLE READ, termasuk normalisasi muatan dan nilai indeks
proses yang dipakai bersama dengan penulis lama. Angka NUMERIC memakai konversi
float→Decimal yang sama dengan asyncpg, termasuk batas pembulatan.

Rencana ditandatangani untuk actor, role, perusahaan/ruang, endpoint dan digest
isi. Rust memeriksa tanda tangan berumur pendek serta perubahan izin/data di DB;
receipt dikunci sebelum tiket, snapshot/config dibandingkan lagi, lalu tiket,
muatan, audit, pemeriksaan bila diperlukan, indeks proses dan receipt disahkan
sekali. Pool tetap maksimum dua koneksi. Default/readers tetap READ ONLY; hanya
unit kerja ini meminta transaksi READ WRITE secara eksplisit. Tidak ada pool,
credential, skema, kontrak siklus, atau penomoran tiket baru.

`TERAFLOW_RUST_SIMPAN_KEDUA=0` memilih Native. Penulis baru hanya dipilih bila
sidecar mengiklankan capability `second_regular_save_v1`, PostgreSQL siap dan
sesi pemanggil belum membawa mutasi/transaksi lain. Sidecar lama atau irisan
di luar dukungan memilih Native sebelum POST. Setelah POST tidak ada fallback
writer. Timeout/galat server adalah hasil belum dikonfirmasi, bukan bukti gagal
commit. Antrean mempertahankan kunci/payload; status/replay memakai receipt
kanonis. HTML tanpa antrean menerima halaman 503 yang mempertahankan formulir
serta tombol mencoba kiriman yang sama, tanpa mengarahkan ke formulir kunci baru.

Receipt memakai tabel, kunci, sidik isi dan bentuk jawaban Native yang sudah ada.
Rollback flag atau kode #66 dapat membaca/replay receipt yang sama. Tidak ada
migrasi/downgrade skema atau pemulihan data bisnis. Jangan mengaktifkan fallback
setelah POST ambigu, mengganti kunci, atau membuat tiket pengganti.

Masih Native: timbang pertama di luar irisan BEBAS/SEKALI antrean di bagian akhir; Simpan sementara tanpa antrean atau di luar
cakupan di bawah; penyelesaian jasa tanpa antrean/di luar irisan,
Bebas di luar irisan antrean di bawah, partai, Pengiriman/Retur/Transfer dan tiket tertaut; koreksi, void,
tutup paksa, cetak, foto, master/akun/setelan dan integrasi PadiFlow. Kandidat
ini hanya memindahkan unit tulis reguler di atas, bukan mesin rumus atau seluruh
backend. Pemanggilan langsung layanan internal di luar entry HTTP tersebut
juga tetap memakai penulis Native. Pembaca Rust/React yang sudah ada tetap mengikuti flag dan guard lama.


## Irisan berikutnya: Simpan sementara reguler melalui antrean

Dari base #67, pilihan ini memakai tiket, snapshot aturan, parser dan receipt yang
sama dengan penyelesaian reguler. Tidak membuka kontrak siklus/pengiriman, stok,
atau skema. Native menyiapkan bacaan kedua, waktu, catatan dan muatan; hasil resmi
dikosongkan dengan `service._kosongkan_hasil`, bukan dihitung sebagai Selesai.
Tiket tetap TERBUKA/AKTIF, tidak membuka pemeriksaan, lalu kembali ke formulir
tiket yang sama. Simpan sementara boleh jumlah karung nol dan bacaan kedua
provisional melebihi bacaan pertama, sesuai Native. Timbang pertama dan tara
lain tidak diubah. Tidak ada perubahan UI, antrean atau pembacaan perangkat.

`TERAFLOW_RUST_SIMPAN_SEMENTARA=0` memilih Native sebelum pengiriman, independen
dari flag penyelesaian. Mode ini memerlukan capability `second_regular_draft_v1`
dan header `X-Timbangan-Kiriman`. Rencana bertanda tangan menyebut aksi, status
terbuka, asal antrean dan tidak ada pemeriksaan. Rust menolak kombinasi tidak sah;
rencana #67 tanpa aksi tetap berarti penyelesaian, dengan status SELESAI.

Receipt tetap memakai kunci/sidik/jawaban Native. Retry identik, termasuk setelah
timeout commit, mengembalikan jawaban yang sama tanpa audit tambahan. Payload
berbeda dengan kunci lama ditolak. Perubahan sementara berikutnya yang memang
baru memakai kunci baru pada tiket yang sama, dengan satu audit per maksud
penyimpanan. Selesai kemudian memakai kunci baru dan audit penyelesaian pada
tiket yang sama. Snapshot stale ditolak; tidak ada fallback setelah POST.

Batas rollback sengaja sempit: #67 membaca receipt antrean Simpan sementara,
tetapi jalur HTML sementaranya tidak memeriksa receipt. Karena itu permintaan
sementara tanpa header antrean tidak dialihkan ke Rust. Sidecar #67 tidak
mengiklankan capability baru: koordinator baru memilih Native untuk sementara,
sedangkan penyelesaian tetap Rust. Koordinator #67 dapat replay receipt baru
serta mengirim rencana penyelesaian lama ke sidecar baru. Skema tetap 0052;
rollback cukup kode/flag, tanpa downgrade atau penghapusan data.

| Jalur tulis yang dipetakan | Keputusan |
| --- | --- |
| Reguler DUA_KALI MASUK, Simpan sementara via antrean | Irisan ini; satu tiket, audit/proses/receipt atomik |
| Reguler DUA_KALI MASUK, Selesai | Sudah #67; regresi diuji setelah Simpan sementara |
| HTML sementara tanpa antrean | Native; batas kompatibilitas receipt #67 |
| Barang Masuk Jasa/titipan | Simpan sementara/Selesai antrean pelanggan tersimpan tanpa pesanan: irisan terpisah di bawah |
| Jasa Timbang Bebas | Sementara (#71) dan Selesai (irisan berikutnya) BEBAS antrean dengan snapshot asli manual/tanpa acuan; varian lain Native |
| Partai, tambah/hapus baris, penyelesaian partai | Native; akumulasi beberapa bacaan/baris, bukan satu bacaan kedua |
| Pengiriman/Retur/Transfer, tiket tertaut, binding siklus | Native; kontrak bersama tidak disentuh |
| Pertama di luar BEBAS/SEKALI antrean, koreksi/void/tutup paksa/cetak/master/akun/integrasi | Native; di luar irisan |

Uji delta memakai `scripts/rust_save/draft_entry.py` melalui runner yang sama:
`UJI_SAVE_ENTRY=draft_entry.py UJI_SAVE_BINARY=/path/to/new/binary`.
Runner hanya membuat database UUID milik fixture pada PostgreSQL loopback dan
menghapus database tersebut dalam `finally`. Arsip source exact #67 diletakkan
lokal di `tools/native67`; binary #67 di `tools/release67-reader` untuk uji
campuran. Keduanya disiapkan dari rilis resmi, tidak dimasukkan ke publikasi.
Bukti fisik alat/iPhone tidak diklaim; UI Chromium 390/1280, dua perusahaan,
Native/React, offline→online dan transaksi PostgreSQL sintetis menguji delta.


## Simpan sementara Jasa/titipan melalui antrean

Satu perluasan mode sementara, bukan penyelesaian jasa: MASUK/DUA_KALI,
TERBUKA/AKTIF, `jasa=true`, pelanggan tersimpan bernilai positif, pemasok kosong,
`jasa_id` kosong, tanpa partai/batch/pengiriman/transfer/binding siklus, dan
aturan snapshot tersedia. Pelanggan yang belum tersimpan, pesanan jasa tertaut,
Jasa Timbang Bebas serta varian lain tetap Native. Identitas pemilik tidak
dibaca dari field formulir; identitas tiket tersimpan dan snapshot yang dibandingkan
ulang di Rust menjadi sumbernya. Owner berubah atau tiket ditutup/dibatalkan
setelah rencana disiapkan berarti stale, tanpa penulisan atau receipt parsial.

`TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA` (bawaan1) dan capability
`second_jasa_draft_v1` terpisah dari mode reguler. Health menambahkan
`X-TeraFlow-Second-Jasa-Draft-Writer`. Rencana internal bertanda tangan menandai
mode jasa; DAO memeriksa pemilik sebenarnya pada tiket terkunci, bukan hanya
klaim rencana. Tanpa capability atau flag0, pilih Native sebelum POST. Plan
lama tanpa penanda jasa tetap reguler; koordinator baru dengan sidecar #68
memilih Native untuk sementara jasa dan mempertahankan Rust reguler.

Bacaan kedua, waktu, catatan/muatan sementara, audit `SIMPAN_SEMENTARA`, proses
milik pelanggan dan receipt disahkan atomik pada tiket yang sama. Tanda titipan,
pelanggan, jasa, pemasok, bacaan pertama, tara lain dan hasil asli tidak ditukar.
Hasil resmi dikosongkan dengan helper Native yang sama; tiket tetap terbuka dan
tidak membuka pemeriksaan. Selesai berikutnya mengikuti irisan terpisah di bawah. Formulir,
parser, perhitungan, perangkat/offline dan kontrak siklus bersama tidak diubah.

Retry identik mengembalikan receipt yang sama; isi berbeda dengan kunci lama
ditolak. Maksud sementara baru memakai kunci baru pada tiket yang sama dan
memiliki satu audit sendiri. Setelah POST ambigu tidak ada fallback penulis.
Flag0 dan source exact #68 membaca ulang receipt antrean jasa baru, tanpa
skema baru/downgrade atau pemulihan data bisnis.

**Mengapa tanpa antrean belum dipindahkan:** source exact #68 pada fixture
sintetis menerima dua POST plain sementara identik, menghasilkan dua audit pada
tiket yang sama dan tidak membuat receipt. Mengizinkan penulis Rust plain pada
rilis ini lalu rollback #68 tidak bisa menjaga replay satu maksud. Diperlukan
fase kompatibilitas Native plain/receipt dan batas minimum versi rollback yang
membacanya sebelum aktivasi Rust plain; itu bukan bagian patch ini. Riwayat lama
atau draf/kiriman perangkat tidak dihapus atau diubah untuk mengatasi batas ini.

Uji delta memakai `UJI_SAVE_ENTRY=jasa_draft_entry.py` dengan runner PostgreSQL
loopback yang sama. `SAVE_PHASE=boundaries` menjalankan hanya tambahan kontrol
source exact #68 plain, plain jasa Native, dan penolakan mode jasa pada tiket
reguler. Arsip source/binary #68 lokal berada di `tools/native68` dan
`tools/release68-reader`, di luar publikasi. Gate mencakup owner dua pelanggan,
dua perusahaan, parity Native/Rust, flag/versi campuran, timeout/ACK, stale,
rollback audit, serta Native/React390/1280 dari Tiket Aktif sampai Riwayat dan
offline→online. Tidak memerlukan CI penuh, transaksi Beta/produksi atau skema baru.


## Selesai Jasa/titipan melalui antrean

Satu perluasan dari #69, dengan cakupan tiket yang sama: MASUK/DUA_KALI,
TERBUKA/AKTIF, jasa=true, pelanggan tersimpan positif, pemasok kosong,
pesanan jasa/batch/pengiriman/transfer/binding siklus kosong dan aturan snapshot.
Mode Selesai jasa hanya menerima transport header antrean; plain/no-JS tetap
Native supaya receipt dan rollback #69 tidak berubah. Jam mundur khusus Admin
dan pengecualian guard lama tetap memakai Native sebelum POST.

Mode baru `second_jasa_save_v1`, flag `TERAFLOW_RUST_SIMPAN_KEDUA_JASA` (default1),
header health `X-TeraFlow-Second-Jasa-Writer`. Mode sementara jasa/reguler dan
Selesai reguler tetap independen. Rencana Selesai jasa wajib menyebut jasa=true,
queued=true dan status akhir SELESAI. DAO memeriksa pemilik pada tiket terkunci,
bukan klaim browser/rencana saja. Plan lama tetap dapat dibaca.

Rumus `logic.hitung`, snapshot aturan, parser, pembulatan NUMERIC, hasil kontrol
serta pembukaan pemeriksaan tetap kanonis. Finalisasi menulis bacaan kedua,
hasil akhir, tiket SELESAI, audit, pemeriksaan bila wajib, proses milik pelanggan
dan receipt dalam satu transaksi. Pelanggan/jasa/pemasok, bacaan pertama dan
tara lain tidak ditukar. Tidak menyentuh kontrak siklus bersama atau stok.

Retry identik, termasuk ACK hilang setelah commit, memutar ulang receipt tanpa
audit, pemeriksaan atau tiket tambahan. Isi berbeda dengan kunci lama ditolak;
permintaan bersamaan berbeda kunci tidak menyelesaikan dua kali. Tidak ada fallback
writer setelah POST ambigu. Flag0 serta source/binary exact #69 membaca receipt
baru dan Detail yang sama. Sidecar #69 memilih Native sebelum POST untuk mode
baru, sambil mempertahankan sementara jasa Rust. Skema0052 tidak diturunkan.

Gate delta `UJI_SAVE_ENTRY=jasa_finish_entry.py` memakai bootstrap/cleanup milik
runner yang sama. `SAVE_PHASE=cutover` hanya menguji cutover: source+binary #69
serta bundle teruji membuka formulir dan mengantrekan Selesai offline; server
fixture berganti ke kandidat pada origin sama, lalu tab/dokumen lama mengirim
kunci sama tanpa reload. Assertion elemen React mencegah salah label fallback;
receipt dikonfirmasi Rust, audit finalisasi dan tiket Riwayat masing-masing satu.
Source/binary lama berada di `tools/native69` dan `tools/release69-reader` lokal,
di luar publikasi. UI, perangkat/offline, rumus, izin dan skema tidak diubah.


## Simpan sementara Jasa Timbang Bebas via antrean

Dari base #70, satu mode baru hanya untuk arah/jenis BEBAS, DUA_KALI,
TERBUKA/AKTIF, bukan titipan jasa, pemasok kosong, pelanggan tersimpan atau
identitas pihak historis, pesanan/batch/pengiriman/transfer/binding siklus kosong.
Snapshot asli harus menyebut kode/arah BEBAS, tara MANUAL, acuan TIDAK_ADA dan
ambang TIDAK_ADA. Snapshot nonkanonis, jenis bebas kustom, sekali/partai, Selesai
BEBAS serta semua permintaan tanpa header antrean tetap Native.

Ini berbeda dari Barang Masuk Jasa: penanda jasa tetap false, referensi lama
bukan dokumen pembanding baru, dan nilai indeks proses memakai semantik BEBAS
Native (tidak dipromosikan menjadi kepemilikan titipan). Mode baru
`second_bebas_draft_v1`, flag `TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS` (default1)
dan health `X-TeraFlow-Second-Bebas-Draft-Writer` independen dari empat mode lama.
Rencana bertanda tangan harus sementara/queued/terbuka/tanpa pemeriksaan; Rust
juga memeriksa aturan asli pada tiket yang terkunci. Plan lama tetap didukung.

Bacaan kedua, waktu, catatan/muatan sementara, audit, proses dan receipt satu
transaksi. Hasil resmi dikosongkan dengan helper Native yang sama dan tiket tetap
terbuka. Tara manual empat desimal/nol, tara lain tersimpan, waktu/bacaan pertama,
FK sampling historis, nomor/acuan/catatan serta baris muatan lain mengikuti helper
kanonis tanpa memilih sampling baru. Isian dokumen yang tidak dikirim UI BEBAS
mempertahankan metadata lama. Mesin rumus, UI, perangkat/offline, otorisasi,
skema dan kontrak bersama tidak berubah; Selesai tetap menggunakan Native.

Retry identik/ACK hilang memutar ulang receipt yang sama, tanpa audit atau tiket
baru. Isi berubah pada key lama atau snapshot owner/status/aturan stale ditolak.
Native hanya dipilih sebelum POST; tidak ada fallback setelah hasil commit ambigu.
Source/binary exact #70 serta flag0 membaca receipt baru. Sidecar #70 memilih
Native sebelum POST untuk BEBAS sementara. Skema0052 tidak diturunkan.

Delta `UJI_SAVE_ENTRY=bebas_draft_entry.py` mencakup dua pelanggan/pihak historis,
dua perusahaan, dua baris muatan dan referensi sampling lama; Native/Rust parity,
karung0/tara0/desimal, retry/paralel/ACK, rollback transaksi/versi dan scope.
`SAVE_PHASE=boundaries` hanya menjalankan dua kontrol penerima tambahan.
Cutover React memakai source+binary+bundle #70: sementara diantrekan offline,
server fixture berganti pada origin yang sama dan dokumen/tab lama mengirim key
sama tanpa refresh; tiket tetap terbuka dan referensi historis tidak hilang.
Source/binary fixture lokal `tools/native70`/`tools/release70-reader` tidak
termasuk publikasi. Runner menghapus hanya database UUID milik fixture.


## Selesai Jasa Timbang Bebas melalui antrean

Dari base #71, mode `second_bebas_save_v1` dan flag independen
`TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS` (default1) menambahkan hanya Selesai
BEBAS/DUA_KALI melalui antrean. Health menyediakan
`X-TeraFlow-Second-Bebas-Writer`. Scope pelanggan/pihak historis, snapshot tara
MANUAL/tanpa acuan/ambang, tiket terbuka aktif tanpa batch/pengiriman/transfer
atau binding sama dengan irisan sementara. Sementara #71 tetap didukung.

SEKALI sudah difinalisasi oleh penulis timbang pertama Native dan tidak masuk
mode ini; PARTAI, tanpa antrean, snapshot/jenis kustom atau tiket tertaut tetap
Native. Rust juga menolak plan BEBAS pada tiket SEKALI atau tiket reguler.
Tidak ada perubahan pada UI, alat, antrean perangkat, rumus, SQL unit tulis,
skema maupun kontrak siklus bersama.

Selesai menjalankan helper kanonis sebelum unit tulis atomik: hasil resmi,
status selesai, indeks proses, satu audit final dan receipt pada tiket yang
sama. Acuan dokumen historis dan baris muatan lain tetap utuh; tidak menjadi
acuan kontrol baru. Retry identik/ACK hilang membaca receipt yang sama. Dua
kunci bersamaan tidak boleh menghasilkan audit final kedua. Pembanding Native
tiket selesai tetap menangani kiriman legacy baru tanpa mengubah hasil lama.
Tidak ada fallback setelah POST ambigu.

Flag0 atau sidecar #71 memilih Native sebelum kirim; source/binary lokal exact
#71 dipakai untuk kontrol replay receipt dan cutover tab lama. Skema0052 tetap
dipertahankan. Bukti rollback lokal bukan deployment rollback produksi.
Delta runner `UJI_SAVE_ENTRY=bebas_finish_entry.py` memeriksa finalisasi,
paritas hasil/tara historis, scope, once-weigh boundary, retry/paralel/ACK,
rollback, UI Native/React390/1280, no-JS Native, serta antrean Selesai dari
React exact#71 pada origin/tab sama setelah server fixture diperbarui.
`SAVE_PHASE=boundaries` hanya kontrol penerima tambahan.


## Kandidat BEBAS Sekali Timbang melalui antrean

Dari base #72, ini satu unit insert sekaligus selesai, bukan perluasan unit
UPDATE timbang kedua. Scope: jenis/arah BEBAS, cara SEKALI, pelanggan Kledo
tersimpan/aktif, satu baris muatan, tanpa nomor polisi/kendaraan/linkage,
sopir wajib dan harus persis nama kanonis master yang sudah ada tanpa alias
pada kunci nama itu. Aturan asli manual/tanpa acuan/ambang. Identitas perangkat
ASCII tetap mengikuti profil existing. Nama sopir baru/alias, kendaraan, nama
pihak bebas, jenis kustom, DUA_KALI/PARTAI, waktu mundur Admin di luar batas
dan seluruh kiriman tanpa antrean tetap Native sebelum POST.

Syarat sopir tidak dilonggarkan: Native mengecualikan PARTAI, bukan SEKALI.
Helper parser/validasi/perhitungan dan pembentukan proses tetap Native; preflight
tidak membuat master atau nomor/tiket. Mode `first_bebas_once_save_v1`, flag
`TERAFLOW_RUST_SIMPAN_BEBAS_SEKALI` default1, header health
`X-TeraFlow-Bebas-Once-Writer` dan respons `X-TeraFlow-Once-Writer` independen
dari enam mode timbang kedua. Tidak ada perubahan skema/dependency/rumus/UI/alat.

Unit Rust mengambil lock receipt lalu advisory kunci timbang pertama yang sama
dengan Native. Dalam satu transaksi: nomor BBS per hari/perangkat (termasuk
pagar penghitung tertinggal), insert tiket/muatan, hasil/status selesai, satu
audit SIMPAN_TIMBANG_1, indeks proses dan jawaban receipt. Tidak ada bacaan
atau waktu timbang kedua; petugas kedua tetap nilai Native untuk SEKALI.
Tanggal fisik mengikuti input operator, sedangkan seri nomor mengikuti hari
server seperti Native; perubahan hari sebelum commit ditolak tanpa insert.

Pelanggan/aturan/sopir/alias/setelan dan akses diperiksa kembali terhadap
snapshot pada penerima Rust. Retry identik/ACK hilang mengembalikan receipt
kanonis, tanpa tiket/audit/nomor baru. Dua formulir/intent baru yang benar-benar
terpisah mendapat nomor/tiket berbeda walaupun semua detail tampak sama; replay
masing-masing kembali ke tiketnya sendiri. Tidak deduplikasi nama/pelat/tanggal
atau bobot. Tidak ada fallback otomatis setelah POST ambigu. Jika Native
tanpa antrean commit sesudah preflight, Rust menolak409 dan reservation-nya
rollback; retry kunci sama memakai pembanding Native dan mengonfirmasi tiket
yang sudah ada.

Rollback flag0 atau source/binary lokal exact#72 dapat membaca/replay receipt
baru pada tiket yang sama; schema0052/0136 tetap. Antrean Native390 dan
React1280 dibuat pada source/binary/bundle#72, lalu dikirim dari origin/tab/
dokumen lama setelah server fixture diperbarui. UI normal Native/React390/1280,
no-JS, ACK503→Coba sinkronkan→200 dan race Native/Rust juga menjadi bukti delta.
Runner: `UJI_SAVE_ENTRY=bebas_once_entry.py`, fase transactions/browser/extra/
intents/recovery/mixed-plain dipisah agar bukti identik tidak diulang.

Tiket/proses default pemilik mengikuti Native, bukan tafsir kepemilikan stok.
Fixture PadiFlow berisi stok/pesanan/receipt;146tabel di luar unit ini tidak
berubah (timbangan_nomor kini termasuk unit insert). Saldo pabrik900kg dan
pelanggan250kg, perintah200kg dan kuantitas tercatat dimuat100kg tetap.
Tidak memanggil PadiFlow dan tidak menyentuh kontrak siklus bersama.


## Satu tambahan Partai Kecil MASUK melalui antrean

Dari #73, mode `partai_append_save_v1` dan flag independen
`TERAFLOW_RUST_PARTAI_TAMBAH` default1 hanya memindahkan Simpan sementara
satu berat baru pada tiket PARTAI MASUK reguler yang sudah terbuka/aktif dan
tidak terkunci. Pemasok tersimpan, satu baris muatan sejenis, urutan timbang
kanonis, tanpa jasa/pesanan/pengiriman/transfer/binding. Pembuatan, Selesai,
Hapus, beberapa berat sekaligus, jenis arah lain, tiket besar di luar batas
plan dan seluruh jalur tanpa antrean tetap Native sebelum POST.

Adapter menjalankan parser berat/karung, batas kapasitas timbangan kecil,
jam dan helper jumlah Native. Karung total boleh kosong saat sementara;
jika diisi harus memenuhi aturan kanonis dan metadata muatan historis tetap.
Tidak menerapkan kelipatan pembulatan jembatan truk atau menghitung hasil
final sebelum tiket ditutup. Baris fisik/tara/hasil lama tidak ditulis ulang.

Rust mengunci receipt, tiket, baris timbang/muatan serta setelan; membandingkan
snapshot dan izin/perusahaan; lalu insert satu penimbangan berkunci `UUID#0`,
update total timbang pertama kanonis, penggantian muatan bila diminta Native,
satu audit TAMBAH_PENIMBANGAN, indeks proses dan receipt secara atomik. Nomor
atau tiket baru tidak dibuat. Dua intent baru sama berat tetap dua tambahan
sah pada tiket yang sama; retry masing-masing tidak menambah lagi. Perubahan
bersamaan ditolak409 agar dihitung ulang dengan kunci sama, bukan ditimpa.

Tidak ada fallback setelah POST ambigu. ACK hilang memakai receipt kanonis.
Kiriman Native tanpa antrean yang sudah memiliki kunci baris tetap memakai
pembanding Native sebelum dispatch; jika commit terjadi setelah preflight,
Rust menolak dan rollback reservation, lalu retry kunci sama mengonfirmasi.
Flag0 dan source/binary lokal exact#73 mempertahankan read/replay tanpa
menurunkan skema0052/0136. Endpoint internal terpisah
`/api/v1/partai/tambah-sementara`; health X-TeraFlow-Partai-Append-Writer.

Runner `UJI_SAVE_ENTRY=partai_append_entry.py` terpisah fase transaksi,
browser dan recovery. UI memakai Tiket Aktif Partai → Simpan sementara →
Partai/Detail/Riwayat pada Native/React390/1280, no-JS, ACK503 dan antrean#73
yang dibuat sebelum update lalu dikirim dari tab/origin/dokumen lama.
Semua fixture terisolasi, tanpa panggilan PadiFlow atau perubahan stok,
perintah, kuantitas tercatat dimuat, receipt maupun kontrak siklus bersama.


## Selesai Partai Kecil MASUK tanpa tambahan berat melalui antrean

Dari#74, mode `partai_finish_save_v1` dan flag independen
`TERAFLOW_RUST_PARTAI_SELESAI` default1 hanya menutup tiket MASUK/PARTAI
reguler terbuka/aktif tidak terkunci yang telah memiliki semua baris timbang.
Pemasok tersimpan, satu muatan sejenis, snapshot aturan sah, tidak ada bacaan
timbang kedua atau jasa/pesanan/batch/pengiriman/transfer/binding. Input berat
harus kosong seluruhnya. Simpan tambahan#74 tetap pada unit lamanya; Create,
Hapus, penutupan sambil menambah berat, arah lain dan tanpa antrean tetap Native.

Jumlah karung wajib sesuai aturan MASUK. Validasi, snapshot tara/aturan,
penjumlahan dari baris tersimpan dan hasil final memakai helper Native yang
sama. Total dapat melampaui kapasitas satu kali angkat: kapasitas telah
berlaku per baris dan helper final tetap memakai math.inf seperti Native.
Waktu/tanggal penutupan mengikuti input operator; identitas tiket, nomor,
bacaan/waktu asli tiap baris, tara historis dan pemilik proses tetap.

Rust mengunci receipt lalu tiket/muatan/baris/setelan, membandingkan snapshot
serta izin/perusahaan; satu transaksi mengganti muatan kanonis bila diminta,
menulis total/hasil/status/tanggal final, satu audit SELESAI_PARTAI, indeks
proses dan receipt. Tidak insert penimbangan/tiket/nomor atau arus stok.
Endpoint internal `/api/v1/partai/selesai`; health
X-TeraFlow-Partai-Finish-Writer. Penulis lama dan kontrak siklus tidak berubah.

Jika tambahan menang race, penutupan stale409 lalu retry kunci sama menghitung
seluruh baris yang sudah sah. Jika penutupan menang, tambahan stale ditolak;
tiket selesai tidak dibuka ulang. Dua intent penutupan tidak dapat membuat
final/audit kedua. Retry identik/ACK hilang membaca receipt sebelum scope
tertutup. Tidak ada fallback setelah POST ambigu.

Flag0 dan source/binary lokal exact#74 membaca/replay receipt baru tanpa
downgrade skema0052/0136. Penutupan Native queued bersamaan berbagi receipt
yang sama. Penutupan plain legacy tidak punya receipt/tautan intent: bila ia
menang race, Rust memberi409; retry mengikuti penolakan Native atas tiket
tertutup422. Jangan mengarang konfirmasi intent atau membuat tiket pengganti;
lihat Detail tiket kanonis. Jalur plain tidak dimigrasikan oleh irisan ini.

Runner `UJI_SAVE_ENTRY=partai_finish_entry.py`: fase transactions/browser/
recovery, paritas hasil/karung/desimal/tara historis/total besar/lintas tanggal,
race tambahan-penutupan dua arah, retry/paralel/ACK, rollback seluruh final,
Native/React390/1280 dari Tiket Aktif hingga Detail/Riwayat dan antrean#74
pada tab/origin/dokumen lama. Semua fixture sintetis dan dibersihkan; tabel
PadiFlow berisi stok/pesanan/receipt dipertahankan tanpa callback/mutasi.
