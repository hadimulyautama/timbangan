# Detail perjalanan Transfer PK tertaut dalam React

Baseline TeraFlow #109: `10e58f6f0a5fded90bdab6e1ba0b013f70b3eebe`, tree `e517bdcc2821e8eceee6ea6d58d3c4c4df0980d2`. PadiFlow #188: `a7f91314362f88f056e1544077e11256b415fc8b`, tree `e296a4e5461930716a5487abc35b828647ddd7a0`.

## Pilihan paket dan inventaris

| Alur | Pemilik dan status |
|---|---|
| Transfer manual G1→G2 TeraFlow | React/Rust mandiri yang sudah ada; tidak mempunyai pengiriman_pk_id. Tidak dimigrasikan ulang. |
| Catat transfer langsung PadiFlow | Gerakan stok parsial tanpa armada/tiket kendaraan; kunci gerakan berbeda dari persetujuan. Tetap sepenuhnya jalur PadiFlow. |
| Perjalanan armada PK tertaut | Satu ID pengiriman_pk untuk satu perjalanan nyata dan satu tiket. Sebelum paket ini, pembaca Rust transfer manual sengaja menolak relasi ini dan detail jatuh ke Native. Paket memindahkan seluruh detail baca terbuka/selesai/historis yang didukung ke React. |
| Detail Pengiriman reguler bersiklus #109 | React dengan Native readonly dan GET binding existing. Tidak berubah. Writer siklus dan ACK tetap pemilik existing. |
| Calon pembaca Rust detail bersiklus | Membutuhkan DAO/DTO dan pagar paritas baru; tidak bisa diselesaikan dengan menyegarkan hash guard lama. Tidak digabung dengan paket UI PK ini. |

Paket PK memberi satu jalur baca utuh dari Riwayat ke tiket terbuka, hasil timbang selesai, status perlu Admin dan rekaman historis, tanpa mengubah kontrak lintas aplikasi.

## Pembacaan dan arti data

GET `/timbangan/api/v1/detail-transfer-pk?id=...` memeriksa dependency akun dan scope sesi existing, membaca satu snapshot lokal PostgreSQL REPEATABLE READ/READ ONLY, lalu memeriksa sesi lagi. Backend tetap **Native readonly**. Tidak ada RPC Rust baru, permintaan PadiFlow, callback, sinkronisasi atau pencatatan stok pada pembacaan.

Snapshot `_pengiriman_pk.id` harus sama dengan pengiriman_pk_id tiket; jenis/arah/cara timbang tetap Transfer Internal dua kali. UUID siklus Pengiriman reguler tidak diciptakan atau dipakai sebagai pengganti ID perjalanan PK. Identitas sumber tidak ditampilkan berdasarkan kemiripan nama/plat/bobot.

Hasil fisik, tara, lintasan, petugas dan riwayat cetak mengikuti proyeksi Native dan angka tersimpan. Muatan lot asal PadiFlow ditampilkan terpisah; selisih truk tidak dibagi ulang ke lot. Status baru/tertunda/menunggu_admin/selesai adalah status sinkronisasi terakhir yang disimpan proses existing, bukan hasil GET stok terkini atau ACK Pengiriman reguler. Selesai timbang dan penyelesaian perjalanan tetap dua status berbeda.

Nilai sumber kosong tetap belum tersedia, tidak menjadi nol. Tiket VOID atau ditutup paksa tetap diberi tanda historis; hasil sebelum pembatalan bukan bukti timbang sah. Snapshot/relasi tidak cocok, bentuk tidak didukung, pemeriksaan historis atau SQLite tetap halaman Native penuh. Barang keluar di bawah satu ton dan Transfer PK langsung tidak mendapat kewajiban tiket baru.

## Penyajian, izin dan kinerja

Komponen TransferDetail yang sudah ada dipakai kembali dengan panel tertaut terpisah; pernyataan manual tidak tertaut tetap berlaku hanya pada transfer manual. Tautan PadiFlow memakai origin resmi dari konfigurasi yang divalidasi dan ID perjalanan eksplisit; izin situs tujuan tidak diganti. Semua koreksi, cetak, pembatalan dan audit tetap pada jalur Native dengan pemeriksaan izin existing.

HTML hanya membaca metadata indeks pengiriman_pk_id untuk memilih endpoint langsung; tidak membuat proyeksi detail kedua. API membuat satu proyeksi lengkap. Browser tidak mencoba rantai pembaca detail umum/transfer manual/Pengiriman sebelum pembaca PK. Refresh hanya GET endpoint yang sama. Tidak ada panggilan peer tambahan. Respons data private/no-store.

## Aktivasi, kompatibilitas dan verifikasi

`TERAFLOW_REACT_DETAIL_PK` default 1. Flag 0 mempertahankan jalur lama; health melaporkan X-TeraFlow-Linked-PK-Detail react-ready/native sesuai flag dan aset. Rollback ke #109 tidak mengubah skema, receipt, audit atau tiket; tab kandidat lama tetap memiliki tautan Native jika endpoint baru belum tersedia. Tidak ada kiriman mutasi baru yang perlu diputar ulang. Writer/callback PK, stok, perangkat, akses dan Pengiriman bersiklus tetap identik.

Fixture dua perusahaan memakai source PadiFlow exact #188 dan layanan existing untuk membuat tiga perjalanan armada 30 kg dari persetujuan 100 kg. Native TeraFlow membuat tiga tiket berkemasan sah dengan tara 0,25 kg: terbuka, selesai hasil30kg, dan hasil29kg yang memerlukan Admin. Retry first memakai tiket sama; callback selesai yang diulang tetap satu mutasi stok30kg. Ini fixture sintetis, bukan pengujian data hidup atau writer baru.

Delta memeriksa salah perusahaan/scope/sesi, GET paralel tanpa perubahan semua155 tabel, nilai sumber kosong, VOID/ditutup paksa, relasi manual/tidak cocok, pemeriksaan, flag, dan Riwayat→Detail→refresh→jejak pada Chromium390/1280. Unit frontend mempertahankan panel manual dan memisahkan hasil fisik/sumber/status. Bukti direct Transfer PK100→60/retry→40, writer perangkat dan siklus yang identik digunakan kembali. Tidak CI penuh; iPhone fisik dan alat tidak diuji dalam paket ini. Fixture/database sementara milik pengujian dibersihkan setelah bukti disimpan.
