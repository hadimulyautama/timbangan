# React timbang kedua Retur manual

Paket ini melengkapi dua keluarga manual mandiri yang formulir pertamanya sudah React: Retur Masuk pelanggan dan Retur Keluar pemasok. Timbang pertama → Tiket Aktif → timbang kedua → Simpan sementara → Selesai → Detail/Riwayat memakai writer dan antrean existing. Retur tertaut PadiFlow tetap Native; tidak mengubah kontrak integrasi.

## Arah dan field kanonis

| Jalur | Timbang pertama | Timbang kedua | Tahap | Pembanding |
|---|---|---|---|---|
| RETUR_MASUK / RETUR_PELANGGAN | Bermuatan | Kosong | Sebelum/setelah bongkar | Surat jalan |
| RETUR_KELUAR / RETUR_SUPPLIER | Kosong | Bermuatan | Sebelum/setelah muat | Surat jalan |

Kedua arah tidak memakai potongan tara kemasan. Form memakai kunci, berat_kg, waktu, jumlah_karung, nomor_acuan, berat_acuan_kg, catatan dan aksi. Tidak menambahkan input tara atau pemilihan ulang pelanggan/pemasok pada timbang kedua. Jumlah karung tetap wajib sebelum selesai menurut kontrak manual existing; pengecualian curah dari pengajuan resmi tidak dimigrasikan ke UI ini. Preview kanonis tetap baca-saja, bukan hasil resmi atau write PadiFlow.

## Guard dan pembaca

Predicate memakai policy.ticket_supported dan policy_outgoing.ticket_supported existing: arah/kode sesuai, dua kali, status terbuka/aktif, tidak terkunci, pelanggan atau supplier tersimpan sesuai arah, satu muatan, bacaan pertama positif dan aturan snapshot kanonis. Jasa, pengiriman/PK, lintasan Transfer, batch pembelian atau relasi integrasi tidak boleh ikut. PostgreSQL diperiksa melalui pointer read-only existing `_linked`, termasuk retur_rincian/customer_returns, kedua pointer retur_supplier, batch dan siklus. SQLite dan tiket legacy/aturan khusus mempertahankan Native. Tidak melonggarkan izin server atau mengubah master identitas.

Rust reader form yang belum melayani kedua arah tetap memakai pembaca kebijakan Native existing. Tidak ada perubahan Rust writer/reader, service kanonis, endpoint POST, receipt, skema, stok, callback, antrean perangkat, alat atau hak akses. Kontrak presentasi menambah enum arah; client lama yang menolak bentuk baru tetap dapat membuka mode=native.

## Aktivasi dan rollback

Global TERAFLOW_REACT_TIMBANG_KEDUA existing dan aset frontend harus siap. TERAFLOW_REACT_TIMBANG_KEDUA_RETUR default1; nilai0 memilih Native saat form baru dibuka. Header health X-TeraFlow-Second-Return-UI=react-ready mengiklankan kesiapan UI, bukan menjamin setiap tiket masuk guard. `?mode=native`, no-JS dan fallback muat tetap ada. Tab yang telah mengantre tidak dihapus atau diberi key pengganti.

Rollback kode/aset ke #105 menjaga skema dan writer/receipt yang identik, dan memutar ulang receipt field UI yang sama. Lantai Native receipt Partai#104, Retur#103, Mandiri#102 dan Bebas#101 tetap berlaku. Tidak ada downgrade skema, backfill, deduplikasi fuzzy, perubahan hasil timbang fisik atau penulis cadangan setelah ACK ambigu.

## Bukti terarah

`return_second_ui_entry.py` dibatasi ke PostgreSQL loopback disposable perusahaan41/42. API memeriksa kedua arah, pihak sesuai id tersimpan, tara nol, preview tanpa mutasi, retry/paralel, rollback source exact#105, scope/status/flag/aset/reader fallback dan invariansi tabel luar. Relasi retur_rincian dan kedua pointer retur_supplier dibuat hanya pada fixture untuk membuktikan Native tetap dipilih tanpa callback atau mutasi transaksi tertaut.

Browser Chromium390/1280 menjalankan kedua alur operator lengkap dan ACK hilang; tab Native exact#105 di kedua arah mengantre sebelum update lalu dikirim pada origin/dokumen/key sama ke kandidat, dilanjutkan sampai Selesai. Uji komponen serta typecheck/build memeriksa bentuk field dan label. Bukti writer #94/#95/#103 dan shell #89/#105 yang identik dipakai ulang. Tidak ada CI penuh, uji transaksi live/Beta atau uji timbangan/printer/iPhone fisik; Chromium tidak diklaim sebagai perangkat fisik.
