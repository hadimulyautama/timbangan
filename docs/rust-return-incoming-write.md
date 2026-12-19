# Retur Masuk lokal melalui antrean

Paket ini memindahkan satu loop RETUR_PELANGGAN/RETUR_MASUK DUA_KALI yang belum tertaut: timbang pertama, Simpan sementara, Selesai, Detail dan Riwayat. Pelanggan harus master Kledo tersimpan dan hidup. Sopir baru/variasi/alias terkonfirmasi serta kendaraan baru memakai resolver dan constraint identitas existing; tidak membuat alias atau menebak hubungan. UI React pertama, formulir kedua Native, perangkat dan antrean tetap pada kontrak sebelumnya.

## Batas dan pemilik

TeraFlow memiliki angka fisik, audit, pemeriksaan timbang lokal, proses bersama dan receipt antrean. PadiFlow memiliki pengajuan/rincian retur, penerimaan/receipt produksi dan stok. Unit ini tidak membuat, mengubah atau memanggil penulis PadiFlow. Retur Keluar tetap Native karena pengajuan resmi curah dapat menentukan kewajiban karung. Pengiriman bersiklus, Transfer PK, jasa, partai, jenis/aturan kustom serta jalur tanpa antrean tetap pada penulis sebelumnya.

Pelanggan dipetakan dari field legacy supplier_id ke pelanggan_id secara kanonis; bukan supplier atau pemilik jasa. Proses bersama tetap pemilik pabrik seperti Native, dengan pelanggan di metadata. Retur tidak dipotong tara: hasil fisik adalah selisih dua bacaan. Parser halaman lama tetap memvalidasi angka tara pada formulir pertama sebelum mengabaikannya; formulir kedua mengabaikan field tara seperti Native. Aturan baku memakai surat jalan, ambang per ton simetris dan inspeksi lokal bila diperlukan. Jumlah karung tetap wajib pada Retur Masuk mandiri.

## Transaksi dan batas tautan

Capability first_return_incoming_v1, second_return_incoming_draft_v1 dan second_return_incoming_save_v1 serta flag TERAFLOW_RUST_RETUR_MASUK (default aktif) memilih tiga mode Rust eksplisit. First memakai mode CustomerReturn pada unit insert existing, prefix RTP dan snapshot pelanggan. Master, nomor, tiket, muatan, audit, proses dan receipt commit/rollback utuh. Dua intent sah mendapat nomor/tiket berbeda; retry memakai kunci asal.

Tahap kedua memakai unit transaksi existing dengan mode Return khusus dan snapshot tiket/muatan/setelan yang dibandingkan ulang. Sebelum dispatch, tiket yang mempunyai baris retur_rincian atau customer_returns memilih Native. Sesudah receipt dan lock tiket FOR UPDATE, server memeriksa ulang kedua tabel secara baca-saja dengan SQL statis/bind. Penulis PadiFlow juga mengunci tiket yang sama sebelum menaut. Tautan yang menang lebih dahulu menahan Rust dengan 409 tanpa perubahan tiket/audit/receipt; retry kunci yang sama dapat masuk jalur Native existing. Link yang datang setelah commit membaca hasil kanonis selesai seperti sebelumnya. Tidak ada lock yang ditahan saat callback, karena unit ini tidak memiliki callback.

Tidak memakai status/plat/nama/tanggal untuk membuat binding atau deduplikasi. Satu intent pertama dan ID tiket tetap hingga selesai; masing-masing aksi sah punya satu audit/receipt. Tidak merotasi kunci setelah ACK tidak pasti dan tidak fallback Native setelah POST Rust ambigu.

## Pemulihan dan verifikasi

Flag/capability/binary lama memilih Native sebelum pengiriman. Backend flag mati menolak intent baru tanpa menulis, tetapi receipt commit tetap bisa replay. Rollback source dan binary lokal dari tree exact #93 mempertahankan skema 0052; tidak mengklaim mengeksekusi image produksi lama. Header health X-TeraFlow-Return-Incoming-Writer membedakan kesiapan paket dari writer existing.

Runner scripts/rust_save/return_incoming_entry.py hanya menerima DB loopback uji_save_* dan fixture dua perusahaan. Fase transactions/gates/edges/browser/recovery membandingkan Native/Rust, izin, nomor, identitas, tara nol, inspeksi, snapshot, tiga tahap retry/paralel/ACK, lock tautan konkuren, rollback, UI 390/1280, dan antrean source #93 yang dikirim setelah update pada tab/origin/kunci yang sama. Semua fixture dibersihkan. Bukti identik writer/identitas/antrean/aset digunakan kembali; tanpa full CI atau Simpan produksi. Perangkat fisik serta penerimaan/stok PadiFlow hidup tidak diuji.
