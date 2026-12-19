# Retur manual HTML: pelanggan dan pemasok

Paket ini melengkapi dua Retur manual tanpa tautan yang sudah memakai Rust melalui antrean: HTML tanpa antrean sekarang memakai unit Rust yang sama dari timbang pertama → Simpan sementara → Selesai → Detail/Riwayat. Tidak menambahkan React timbang kedua, antrean, skema, komoditas, penulis stok, callback atau perangkat. Fallback Native tetap ada.

## Arah, identitas dan angka

Retur Masuk RETUR_PELANGGAN: pertama bermuatan, kedua kosong, pemilik pelanggan tersimpan. Retur Keluar RETUR_SUPPLIER: pertama kosong, kedua bermuatan, pemilik supplier tersimpan. Field formulir lama bernama supplier_id untuk keduanya; pemetaan server masing-masing ke pelanggan_id atau supplier_id dipertahankan. Nomor seri RTP/RTS, identitas sopir/kendaraan baru, alias yang terkonfirmasi, master jenis dan izin tenant tetap mengikuti unit existing. Tidak menyatukan identitas berdasarkan kesamaan nama/pelat.

Kedua Retur mengikuti aturan Native yang sama: tara_lain dan tara_per_karung disimpan nol. Bacaan kosong fisik tetap menjadi berat kosong, bukan diganti potongan kemasan. Acuan SURAT_JALAN dan kontrol PER_TON/SIMETRIS tetap kanonis. Contoh sintetis: bermuatan 15.000, kosong 5.000, netto dan barang 10.000 kg; urutan masukan berlawanan untuk kedua arah. Snapshot aturan, angka pertama, waktu fisik dan identitas tidak ditimpa oleh replay. Proses tetap pabrik/internal, bukan realisasi stok PadiFlow.

Scope: DUA_KALI, aktif, tidak terkunci, satu muatan dengan snapshot aturan standar, pihak tersimpan, tanpa jasa/order, purchase batch, pengiriman/PK/transfer atau pointer Retur PadiFlow. Validasi pointer termasuk retur_supplier.penerimaan_tiket_id tetap berlaku; bukan hanya timbangan_transaksi_id. Pemeriksaan tautan diperiksa lagi di transaksi Rust setelah lock tiket. Tautan bersamaan mengalahkan rencana lama; writer baru menolak dan jalur tertaut tetap layanan existing. Tidak menjalankan writer integrasi dalam pengujian batas scope.

## Receipt dan satu penulis

TERAFLOW_RUST_PLAIN_RETURN dan TERAFLOW_NATIVE_PLAIN_RETURN_RECEIPT default1. Capability first_return_incoming_plain_v1, first_return_outgoing_plain_v1, second_return_incoming_plain_v1 dan second_return_outgoing_plain_v1 menegosiasikan mode HTML di atas flag/kemampuan unit arah dan identitas existing. Health X-TeraFlow-Plain-Return-Writer serta X-TeraFlow-Native-Plain-Return-Receipt membedakan kesiapan Rust dari lantai Native.

Marker plain_return hanya return_incoming atau return_outgoing pada queued=false dan tidak boleh bercampur marker keluarga/transport lain. Nomor, master identitas, tiket, muatan, proses, audit dan receipt memakai transaksi existing; tidak ada double-write. Native menggunakan pembungkus receipt yang sama serta marker kepemilikan internal request.state; tidak mempercayai marker dari browser. Aktor/hak akses diperiksa ulang; UUID/owner/path/payload/proof snapshot tetap diperiksa server.

Satu intent dan retry paralelnya menghasilkan satu tiket, satu nomor dan satu audit setiap aksi. Dua intent sah yang disiapkan sebelum menyimpan tetap berbeda meski detail sama. Simpan sementara baru adalah aksi baru, bukan dideduplikasi berdasarkan angka. Audit pemeriksaan tambahan hanya bila memang diwajibkan kontrol Native dan berada pada entitas pemeriksaan. GET pilihan cetak tidak membuat receipt cetak atau pekerjaan printer; tiket terbuka/VOID tetap tidak boleh dicetak. Tanda terima memakai renderer dan kontrak angka existing. Tidak menguji printer fisik.

Pembatalan tetap Native dan mengikuti izin existing: operator boleh pada tiket terbuka/aktif; selesai menjadi wewenang Admin. VOID mempertahankan bacaan/tara dan jejak asli. Replay receipt tidak menghidupkan kembali tiket atau menambah audit timbang. Tidak memakai hapus permanen.

## Klien lama dan rollback

Flag/capability belum siap memilih Native kompatibel sebelum dispatch. Sesudah commit atau kiriman ambigu, tahan dan gunakan receipt/kunci yang sama; jangan fallback menulis lagi atau membuat ID pengganti. Receipt pending milik request lain ditahan. Rust dan Native dapat membaca hasil satu sama lain, termasuk setelah ACK hilang. Flag Native0 menahan intent baru, tetap membaca receipt selesai.

Lantai rollback penulisan HTML Retur adalah kode/image kompatibel paket ini dengan TERAFLOW_RUST_PLAIN_RETURN=0, mempertahankan skema0052/data/receipt. Source/image102 belum menghormati receipt HTML kedua Retur sehingga bukan rollback writer aman setelah mode baru aktif. Lantai Titipan/Transfer102 dan Bebas101 tetap dipertahankan; image100 tetap bukan rollback HTML Bebas. Tidak menurunkan skema, menghapus histori atau backfill.

Kunci pertama legacy102 yang masih memiliki kunci_kiriman dapat diadopsi melalui comparator Native tanpa tiket/audit tambahan. Draf tanpa proof yang belum pernah menyimpan angka kedua dapat memulai receipt. Bila angka kedua sudah tersimpan tetapi hasil kiriman lama tidak diketahui, tahan503 tanpa retry buta, tanpa mengganti UUID dan tanpa mengaku sudah tahu hasil sebelumnya. Kunci kosong/nonkanonis tetap Native legacy; tidak diklaim idempoten oleh writer baru. Antrean existing tetap JSON dan tidak dialihkan menjadi HTML.

## Verifikasi dan batas

Uji delta memakai dua perusahaan dan PostgreSQL disposable dengan skema resmi, meliputi paritas Native/Rust seluruh tahap, master pihak tersimpan, identitas baru/alias, urutan fisik, angka tanda terima, kontrol, retry/paralel, ACK hilang, rollback atomik, flag/capability, akses tenant/aktor, snapshot stale, tab lama dan pembatalan. Browser operator HTML/no-JS diuji pada 390/1280; tab antrean exact102 mengirim sesudah pembaruan dalam dokumen/origin/key yang sama lalu menyelesaikan tiket di Riwayat. Bukti yang tidak berubah dari rilis sebelumnya dipakai ulang.

Tidak ada Save Beta/produksi, CI penuh, biaya/akses baru, perubahan kontrak PadiFlow atau uji Safari/iPhone/alat/printer fisik. Browser headless menggunakan reduced-motion existing untuk pemeriksaan fungsi. Fixture sementara milik tes dibersihkan dan bukti disimpan privat; data operasional tidak masuk repository.
