# Penulis timbang kedua reguler

Satu unit kerja Laravel for Rust menyelesaikan tiket Barang Masuk reguler:
MASUK, DUA_KALI, nonjasa/nonpartai, pelanggan/jasa/batch kosong, tanpa snapshot
pengiriman, pengiriman PK, lintasan transfer, atau binding siklus. Aturan
snapshot wajib tersedia. Aksi sementara dan jam mundur khusus Admin tetap Native.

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

Masih Native: semua timbang pertama; Simpan sementara; penyelesaian jasa,
Bebas, partai, Pengiriman/Retur/Transfer dan tiket tertaut; koreksi, void,
tutup paksa, cetak, foto, master/akun/setelan dan integrasi PadiFlow. Kandidat
ini hanya memindahkan unit tulis reguler di atas, bukan mesin rumus atau seluruh
backend. Pemanggilan langsung layanan internal di luar entry HTTP tersebut
juga tetap memakai penulis Native. Pembaca Rust/React yang sudah ada tetap mengikuti flag dan guard lama.
