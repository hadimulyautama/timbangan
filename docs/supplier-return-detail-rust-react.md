# Detail Retur Supplier: UI React dan snapshot Rust

Baseline produksi #112 `ff905c85636dedb4aff98b336cd4a48bc81cdf4f`, tree `4f2804765d67d8d27c5e4056575e295a5d17127a`. PadiFlow #188 tetap otoritas pengajuan, pencatatan dan stok; tidak ada perubahan peer.

## Pilihan paket dan inventaris

Penulis standar mandiri tetap 20/20 alur dan formulir utama React tetap 10/10 keluarga sesuai operator-migration-coverage.md. Detail Pengiriman bersiklus dan perjalanan PK memakai pembaca lokal Rust sejak #111–112. Ini tidak mencakup writer integrasi.

Writer Pengiriman bersiklus pada routes/pos.py meneruskan first/finish ke siklus_pengiriman, dengan UUID siklus, kunci intent, binding unik, preview, receipt dan callback. Transfer PK mempunyai ID perjalanan sendiri, satu tiket, callback di transfer_pk dan ledger di PadiFlow. Perpindahan PK langsung tanpa armada dan G1→G2 manual adalah kontrak berbeda. Bukti reader #112 tidak membuktikan cutover writer Rust, ACK hilang atau mixed-writer rollback. Karena urutan rilis lintas owner dan seluruh efek itu belum dipakukan untuk kandidat writer baru, paket ini memilih pembacaan Retur Supplier yang dapat dirilis independen.

Paket menutup satu alur baca operator: Riwayat → Detail Retur Keluar pemasok → pengajuan/pengeluaran awal/pencatatan efektif → hasil fisik dan jejak/cetak → refresh dan kembali. Tindakan koreksi, cetak, timbang lanjutan dan audit tetap melalui rincian Native sesuai izin existing. Tidak memindahkan writer, callback, stok, antrean/perangkat, skema, pengiriman tertaut atau aturan satu ton.

## Batas pembaca

GET /timbangan/api/v1/detail-retur-supplier memerlukan sesi existing, scope sebelum/sesudah pembacaan dan ID sah. Local snapshot Rust menggunakan transaksi REPEATABLE READ READ ONLY dan pagar ruang DB/perusahaan, akun bersama, versi profil serta peran produk yang sama dengan dua reader #112. Satu SELECT bisnis memuat nilai hasil tersimpan, muatan, cetak/petugas dan supplier FK. Kolom supplier_ref tambahan berada pada hasil SQL, hanya dimasukkan ke DTO internal kind supplier_return; JSON dua reader existing tidak berubah.

Penyajian Native kanonis dan rincian_supplier.baca/periksa tetap dipakai. Transaksi lokal berakhir sebelum GET PadiFlow; izin produk/akun/gudang dan cookie produksi_lihat tetap diproses helper existing, tanpa token/sesi baru. GET tidak memverifikasi, menerima stok, atau mengirim sinkronisasi. Tanpa akses sumber, hasil fisik tetap dapat dibaca sesuai izin TeraFlow; status dibatasi/tidak_pasti tidak berubah menjadi sukses atau angka nol. Field finansial tidak diteruskan.

Cakupan lokal: RETUR_KELUAR, RETUR_SUPPLIER, Dua Kali, supplier tersimpan, nonjasa, nonpartai, tanpa pointer Pengiriman/Transfer. Tiket terbuka, selesai, VOID dan ditutup paksa memakai arti historis existing. Pemeriksaan atau struktur tidak didukung mempertahankan seluruh halaman Native. Relasi pengajuan tidak ditebak dari catatan/nama/pelat/tanggal; belum_terhubung tetap sah untuk tiket mandiri.

## UI dan angka

TeraFlow memiliki bacaan fisik/tara; catatan PadiFlow mempunyai makna sendiri. UI mempertahankan hasil fisik, pengajuan, pengeluaran awal historis, pencatatan efektif, pembatalan administratif dan keberadaan sebagai kelompok berbeda. Pernyataan kembali atau selesai gudang bukan receipt penerimaan pemasok/gudang. Tidak mengubah bacaan atau mengurangi ulang stok. Urutan Retur Keluar tetap kosong sebelum muat lalu bermuatan sesudah muat. Nilai tersimpan, null, catatan dan cetak ulang/petugas dipertahankan.

Form React tidak menulis nilai atau mengubah akses. Muatan normatif PadiFlow bukan pembacaan timbangan. Jalur baru memakai satu API detail, tidak mencoba rangkaian pembaca bisnis lain pada sukses. Refresh hanya GET; query tidak disimpan di service worker atau luring.

## Fallback dan rollback

TERAFLOW_REACT_SUPPLIER_RETURN_DETAIL default1 mengendalikan UI/read endpoint; off mengembalikan halaman Native utuh. TERAFLOW_RUST_SUPPLIER_RETURN_DETAIL default1 mengendalikan snapshot, dengan capability detail_supplier_return_v1 dan guard sumber khusus. Flag Rust off, proses/capability lama atau kegagalan baca memilih proyeksi Native; flag global pembaca tertaut juga tetap dihormati.

Binary #112 tanpa capability baru tidak menerima RPC kind baru. Native projection dan helper sumber tetap menyajikan kontrak baru yang setara. Source guard tidak cocok memilih seluruh Native. Frontend lama tetap boleh menampilkan Native; frontend baru dengan endpoint backend lama 404 kembali ke mode=native dan tujuan Riwayat lokal yang aman. Tidak ada downgrade skema atau perubahan receipt/audit/ledger saat rollback. Tidak mengklaim image lama sudah dideploy ulang ke produksi untuk pengujian.

## Pembuktian dan batas

Uji delta sintetis memakai Native route/template exact #112 dan HTTP PadiFlow tree e296a4e5461930716a5487abc35b828647ddd7a0. Dua perusahaan dan operator/admin, fisik50kg/pengeluaran awal50kg/pencatatan efektif20kg, paralel GET, 155 tabel invariant, source lama, terputus/ditolak/supplier berbeda, izin produk nyata dicabut, scope salah dan race peran diuji. Browser Chromium390/1280 melalui Riwayat, refresh, jejak/cetak dan fallback backend lama; ini bukan iPhone atau alat fisik.

Bukti identik writer/perangkat, policy dan helper PadiFlow dipakai kembali. Hanya delta frontend, tipe/build, regresi dua reader berbagi snapshot dan gerbang resmi image dijalankan. Tidak CI penuh, biaya/akses baru, perubahan peer atau uji data Beta/produksi. Hasil terukur adalah fixture cloud, bukan jaminan latensi produksi. Fixture milik run dibersihkan setelah bukti disimpan.
