# Timbang kedua Jasa Timbang Bebas

Base produksi #60, 6b79caa5f88858d7c089cc5ee06644c13441b62f. Irisan tunggal: arah dan jenis BEBAS, DUA_KALI, TERBUKA, AKTIF, bukan jasa titipan, tanpa supplier, pengiriman_pk_id, pengiriman_snapshot, atau lintasan_transfer. Jenis bebas kustom, sekali timbang, partai, Pengiriman, Retur dan Transfer tetap Native.

BEBAS berbeda dari Barang Masuk Jasa: aturan asli menggunakan TARA_MANUAL dan ACUAN_TIDAK_ADA. Native memperlakukan timbang pertama sebagai bermuatan dan timbang kedua kosong; label mengikuti aturan itu. Pemilik dapat berasal dari pelanggan tersimpan atau nama pihak historis. Tidak ada label titipan, nota supplier, atau field dokumen baru. Referensi historis, tara empat desimal/nol dan tara lain tetap milik penulis/perhitungan Native; tidak dihapus, dibulatkan atau diposting ulang sebagai dokumen kosong.

Flag TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS dan TERAFLOW_RUST_TIMBANG_KEDUA_BEBAS default 0, di atas flag timbang kedua yang sudah ada. Flag React off mempertahankan tampilan Native; flag Rust off atau gangguan pembaca kembali membaca Native. Identitas sesi/perusahaan dan kebijakan akses tetap diperiksa backend. Payload publik menambah arah MASUK/BEBAS agar UI tidak menebak identitas dari nama komoditas.

Penulis, kalkulator, rute pratinjau/Simpan, kunci, antrean perangkat/offline, SW dan jalur Detail tidak berubah. Bukti #60 yang sumbernya identik dipakai ulang; delta wajib membuktikan PostgreSQL/Rust/Native setara, scope, sesi/perusahaan, serta Tiket Aktif → buka → preview → Simpan → Detail pada 390/1280 dan satu pemulihan offline. Semua fixture berada di database loopback kosong milik gerbang dan dibersihkan. Tidak ada Simpan produksi, CI penuh, biaya/akses baru atau patch lintas aplikasi.
