# Transfer manual G1 ke G2 melalui antrean

Paket ini memindahkan satu alur operator yang sudah tersedia: pilih Transfer Internal, timbang pertama, Simpan sementara timbang kedua, lalu Selesai dan baca Detail/Riwayat. Formulir pertama React/Native dan formulir kedua Native, pembacaan alat, pratinjau, rumus, pembulatan, salinan tara dan antrean perangkat tetap memakai kontrak sebelumnya.

## Batas penulis dasar #85

Hanya TRANSFER/DUA_KALI, satu baris muatan TRANSFER, aturan asli MANUAL/TIDAK_ADA, lintasan terstruktur versi 1 dari G1 aktif ke tumpukan G2 atau silo PK aktif G2. Sopir harus master kanonis tersimpan tanpa alias. Kendaraan boleh kosong sesuai Native; bila pelat diisi, kendaraan harus sudah tersimpan. Nama lintasan dipotret saat timbang pertama; perubahan master berikutnya tidak mengganti snapshot tiket.

Tidak mencakup pengiriman PK, siklus Pengiriman, supplier/pelanggan/pesanan/batch, aturan kustom, lintasan teks bebas lama, kendaraan/sopir baru atau Simpan tanpa antrean. Jalur itu tetap memilih Native sebelum pengiriman RPC. Tidak ada migrasi skema, perpindahan stok atau panggilan PadiFlow dalam unit manual ini. Proses bersama adalah indeks tiket yang sama, bukan posting stok.

## Transaksi dan retry

FirstMode pada server memilih unit SQL pertama Incoming atau Transfer; prefix tidak berasal dari pengguna. Incoming tetap MSK; manual Transfer tetap TRF. Receipt dikunci lebih dahulu lalu advisory lock intent pertama, sama dengan Native. Penomoran, tiket, muatan, audit, indeks proses dan jawaban receipt commit bersama. Dua formulir sah menghasilkan dua tiket; retry satu intent membaca jawaban yang sama.

Timbang kedua memakai unit transaksi yang sudah ada dengan dua mode Transfer khusus. Tiket, muatan, konfigurasi, sesi dan cakupan perusahaan dibandingkan ulang di server. Snapshot lintasan dan timbang pertama tidak ditulis ulang. Finalisasi menambah satu audit final dan memperbarui tiket yang sama. Setelah RPC dikirim, kegagalan atau timeout tidak menjalankan penulis Native. Operator memeriksa status atau mengirim ulang kunci asal.

## Flag dan rollback dasar #85

`TERAFLOW_RUST_TRANSFER_SIMPAN` default aktif. Tiga kapabilitas wajib: `first_transfer_manual_v1`, `second_transfer_manual_draft_v1`, `second_transfer_manual_save_v1`. UI gateway dan sidecar memeriksa cakupan masing-masing. Flag mati atau sidecar versi lama memilih Native sebelum RPC. Flag backend mati menahan intent baru yang terlanjur diarahkan kepadanya; receipt yang sudah commit tetap dapat dibaca/diputar ulang. Rollback ke source dan binary #84 mempertahankan skema 0052, receipt, tiket, hasil fisik dan snapshot; tidak menurunkan skema atau menghapus antrean perangkat.

## Audit sisa jalur

| Alur | Pembacaan/formulir | Penulis tersisa dan alasan |
| --- | --- | --- |
| Pengiriman bersiklus | React/Rust tersedia; shell awal terikat identitas sumber | Native first/finish/correct menjaga binding perusahaan+siklus, versi acuan normatif, receipt dan ACK terpisah. Tidak disatukan dengan Transfer manual. |
| Transfer dari PK | Native shell mengunci perjalanan sumber | Native transaksi lokal lalu sinkronisasi perjalanan PadiFlow setelah commit; PadiFlow tetap otoritas stok. |
| Partai Kecil KELUAR lama | Tiket historis masih dapat dibaca | Pemilihan KELUAR saat ini menuju Pengiriman. Tidak mengaktifkan kembali jalur lama demi migrasi. |
| Transfer manual | Formulir pertama React/Rust; formulir kedua Native | Tiga aksi antrean pada paket ini; cakupan di luar batas di atas tetap Native. |
| MASUK reguler internal/hasil samping | Loop rilis #83/#84 dengan penulis sebelumnya #67/#68 | Sudah tercakup; hanya regresi unit pertama yang difaktorkan, tidak membuat writer kedua. |

Aturan PadiFlow #177 tidak diubah: acuan bobot normatif dari barang yang tercatat dimuat berbeda dari hasil fisik TeraFlow. Tiket Transfer berarah TRANSFER tidak menjadi tiket KELUAR sah bagi kewajiban tiket pengiriman 1.000 kg. Tidak mengubah kelayakan picker, tautan, receipt, saldo atau status pengiriman.

## Verifikasi terarah

`scripts/rust_save/transfer_entry.py` menggunakan database PostgreSQL sementara per perusahaan dan entry point operator yang sesungguhnya. Fase transactions/gates/browser/recovery memeriksa Native versus Rust, tiga tahap satu tiket, dua intent, race, rollback, ACK hilang, cakupan perusahaan, master berubah, flag, binary lama, HP 390 dan desktop 1280. Data hanya sintetis. Pemeriksaan aset/health sesudah rilis baca-saja; perangkat timbangan, printer dan iPhone fisik memerlukan bukti perangkat terpisah.

## Perluasan identitas Transfer manual

Paket lanjutan setelah #92 melengkapi satu loop yang sama dengan sopir baru, variasi nama master atau alias yang sudah terkonfirmasi, serta kendaraan baru. Kendaraan tetap opsional. Resolver identitas #91 dan unit first-weigh yang sama dipakai kembali; tidak ada writer atau tabel baru. Alias tidak dibentuk otomatis dan tidak diubah. Tidak menggabungkan identitas berdasarkan kemiripan, pelat, tanggal atau berat.

Hanya pada Transfer manual terstruktur berantrean, flag TERAFLOW_RUST_TRANSFER_IDENTITAS (default aktif) dan capability first_transfer_identity_v1 mengizinkan rencana identitas tambahan. Flag identitas sopir/kendaraan yang sudah ada serta privilege existing tetap wajib; tidak ada GRANT baru. Rencana kanonis lama tidak memerlukan capability tambahan. Health menambah X-TeraFlow-Transfer-Identity-Writer; kesiapan dasar tiga tahap Transfer tetap terpisah.

Master sopir/kendaraan, penomoran TRF, tiket, satu muatan, audit awal, proses bersama dan receipt berada dalam satu transaksi existing. Constraint nama/pelat memilih registrar pemenang; ejaan master, status/catatan kendaraan existing dan metadata tiket/proses dipertahankan. Snapshot lintasan, identitas dan hasil timbang pertama tetap pada tiket yang sama saat Simpan sementara dan Selesai. Tidak ada posting stok, pesanan, receipt atau callback PadiFlow dari unit manual ini.

scripts/rust_save/transfer_identity_entry.py menguji delta dengan fixture PostgreSQL sementara dua perusahaan: kombinasi identitas, loop Native/Rust, retry/paralel, dua intent sah, dua aktor, ACK hilang, stale master/izin/lintasan, rollback seluruh master sampai receipt, UI 390/1280, serta antrean source #92 yang dikirim sesudah update pada tab/origin/kunci yang sama. Bukti identik dari tiga tahap Transfer #85 dan helper identitas #90–92 digunakan kembali. Tidak menjalankan full CI atau Simpan produksi.

Flag perluasan yang mati memilih Native hanya sebelum dispatch bila work belum tersimpan. Backend flag mati menahan intent baru tanpa mutasi; receipt yang sudah commit dapat replay. Source #92 dan binary lokal dari tree exact #92 dapat membaca/replay hasil kandidat; pengujian ini tidak mengklaim mengeksekusi image produksi lama. Skema 0052 dipertahankan. Jalur tanpa antrean, lintasan bebas lama, Transfer PK, pengiriman/siklus tertaut, alat dan aturan PadiFlow tetap pada jalur sebelumnya. Tidak menghapus fallback.
