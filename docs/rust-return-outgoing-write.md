# Retur Keluar manual melalui antrean

Satu alur RETUR_SUPPLIER/RETUR_KELUAR DUA_KALI yang belum tertaut: timbang pertama truk kosong, Simpan sementara, Selesai setelah truk bermuatan, Detail dan Riwayat. Supplier Kledo tersimpan wajib; identitas sopir baru/variasi/alias terkonfirmasi dan kendaraan baru memakai helper existing. Retur Masuk #94 tidak dimigrasikan ulang. UI React pertama, formulir kedua Native, perangkat dan antrean tidak berubah.

## Angka, identitas dan transaksi

Arah tidak disimpulkan dari besar angka: bacaan pertama adalah kosong dan kedua bermuatan. Contoh 5.000→15.000 kg menghasilkan netto/berat barang 10.000 kg, tanpa potongan tara retur. Bacaan akhir yang tidak melebihi kosong ditolak seperti Native. Jumlah karung wajib pada retur mandiri; acuan surat jalan, ambang simetris dan inspeksi lokal tetap kanonis. Parser tara halaman pertama tetap memvalidasi angka mentah sebelum mengabaikannya, halaman kedua mengabaikan tara seperti sebelumnya.

Field generic supplier_id tetap supplier_id, bukan pelanggan. Proses bersama tetap pemilik pabrik/id kosong, dengan supplier di metadata. Nomor resmi RTS dipilih server. Mode SupplierReturn pada unit first-weigh existing menyatukan master, nomor, tiket, muatan, audit, proses dan receipt dalam satu commit/rollback. Dua mode lanjutan memakai dispatcher/SQL existing dan menjaga ID/kunci awal, identitas, aturan dan hasil fisik pertama. Satu aksi sah punya satu audit/receipt; retry membaca hasil yang sama. Dua intent pertama yang berbeda tetap dua tiket/nomor, tidak deduplikasi nama/pelat/tanggal/berat.

## Batas PadiFlow

PadiFlow memiliki pengajuan retur supplier, rincian/unit resmi, realisasi/ledger dan stok. TeraFlow lokal tidak memanggil callback pemindahan stok atau menulis penerimaan PadiFlow. Semua baris retur_supplier yang menunjuk tiket, termasuk status dibatalkan/selesai_gudang serta referensi penerimaan_tiket_id historis, tetap memilih Native sebelum dispatch. Curah tertaut tidak dipindahkan; sumber resmi kg tetap boleh diselesaikan Native tanpa karung fiktif, sedangkan batal/campuran/tidak sah memakai aturan Native.

Penulis PadiFlow mengambil lock tiket sebelum menghubungkan. Rust mengunci receipt lalu tiket FOR UPDATE dan membaca ulang retur_supplier dengan SQL statis/bind. Link yang menang lebih dahulu menahan Rust dengan 409 tanpa mutasi tiket/audit/receipt; retry kunci asal dapat masuk jalur Native existing. Tidak ada lock yang ditahan lintas callback, tidak ada callback dalam unit lokal ini, dan tidak ada fallback setelah POST ambigu. Pengiriman bersiklus, Transfer PK, retur tertaut/curah, pihak bebas, aturan kustom/partai serta jalur tanpa antrean tetap pada penulis sebelumnya.

## Capability, pemulihan dan bukti

Flag TERAFLOW_RUST_RETUR_KELUAR default aktif bersama first_return_outgoing_v1, second_return_outgoing_draft_v1 dan second_return_outgoing_save_v1. Header X-TeraFlow-Return-Outgoing-Writer menyatakan kesiapan paket terpisah dari Retur Masuk. Flag/capability/binary lama memilih Native sebelum dispatch; backend flag mati menahan intent baru tetapi tetap membaca receipt commit. Source dan binary lokal dari tree exact #94 diuji read/replay, bukan klaim menjalankan image produksi lama. Skema 0052 tidak diturunkan.

scripts/rust_save/return_outgoing_entry.py menggunakan DB loopback uji_save_* dua perusahaan, fase transactions/gates/edges/bulk/browser/recovery. Delta membandingkan Native/Rust dari entry point operator, arah kosong→bermuatan, supplier/identitas, RTS melewati 999, tiga tahap retry/ACK/paralel, izin, stale/link race di lock nyata, rollback/inspeksi, batas Native curah dengan stok fixture invariant, HP390/desktop1280, serta antrean exact #94 pada tab/origin/kunci sama. Fixture dibersihkan. Bukti ekuivalen #90–94 dipakai kembali, tanpa CI penuh, transaksi Beta/produksi, perubahan perangkat atau akses baru. iPhone/timbangan/printer fisik dan realisasi stok PadiFlow hidup tidak diuji.
