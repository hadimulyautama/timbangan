# Barang Masuk Titipan: timbang pertama melalui antrean Rust

Paket melengkapi satu alur operator: Beranda → Barang Masuk Jasa/Titipan → timbang pertama → Tiket Aktif → Simpan sementara → Selesai → Detail dan Riwayat. Dua aksi kedua memakai penulis Jasa yang sudah ada; tidak membuat writer kedua atau mengulang rilis #85.

Cakupan baru hanya timbang pertama MASUK/DUA_KALI melalui antrean, empat kode GABAH_BASAH, GABAH_KERING, BERAS_PK dan BERAS_MASUK, dengan pelanggan Kledo aktif tersimpan, kendaraan tersimpan, serta sopir kanonis tersimpan tanpa alias. `boleh_jasa` tetap diverifikasi backend. Supplier harus kosong, `jasa=true`, pelanggan tetap pemilik, pesanan jasa kosong. Pesanan tertaut, identitas baru/alias, komoditas lain, no-queue, pengiriman/transfer atau batch tetap Native sebelum RPC.

Gateway memakai parser, aturan, pembulatan dan validator Native, lalu rencana disegel terhadap identitas sesi dan snapshot. Unit SQL bersama menerima mode IncomingJasa yang dipilih controller terverifikasi, bukan awalan dari formulir. Master pelanggan dikunci/dibandingkan ulang; konfigurasi, jenis, kendaraan, sopir dan akses memakai pagar yang sama. Receipt, advisory lock intent, nomor MSK, tiket, muatan, satu audit awal dan indeks proses commit bersama. Indeks proses dimiliki pelanggan; bukan posting stok/pesanan PadiFlow.

Dua intent sah mempertahankan dua nomor/tiket. Setelah kiriman dikirim ke Rust, timeout tidak memilih Native; gunakan receipt/status asal. Retry identik membaca hasil lama, termasuk setelah timbang kedua selesai atau master berubah. Koreksi isi kunci yang sudah commit ditolak. Pesan dan URL sukses sama dengan Native Jasa.

`TERAFLOW_RUST_TIMBANG_PERTAMA_JASA` default aktif, kapabilitas `first_incoming_jasa_v1`. Gateway flag mati atau binary lama memilih Native sebelum dispatch. Backend flag mati menahan intent baru tetapi tetap membaca receipt yang sudah commit. Rollback source/binary exact #85 mempertahankan skema 0052 dan receipt; tidak menghapus storage/antrean/draf, menurunkan skema, atau mengganti key setelah ACK ambigu.

Audit alternatif Retur menemukan aturan khusus retur supplier curah membaca satuan pengajuan PadiFlow untuk kewajiban karung. Retur tidak digabungkan ke paket Titipan ini. Tidak ada perubahan aturan/penulis Retur, kontrak Pengiriman, stok, receipt PadiFlow, perangkat, skema atau legacy aktif.

Uji terarah memakai fixture PostgreSQL terisolasi per perusahaan, Native–Rust empat komoditas/dua pelanggan sampai akhir, owner/status berbeda, input desimal/karung, perubahan master/akses, retry/paralel/ACK, rollback, antrean first exact #85 dalam tab sama setelah cutover, HP 390 dan desktop 1280. Bukti antrean lanjutan yang identik dipakai ulang; hanya delta unit pertama dan regresi mode SQL bersama diuji lagi. Browser sintetis bukan bukti iPhone/timbangan/printer fisik. Pemeriksaan produksi hanya health/identitas/aset baca-saja.
