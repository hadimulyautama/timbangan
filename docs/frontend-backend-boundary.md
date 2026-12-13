# Frontend dan backend TeraFlow

Frontend berada di frontend/ dan dibangun mandiri dengan React + TypeScript. Satu shell, tema, navigasi dan bundle digunakan lintas halaman. Komunikasi aplikasi memakai REST/JSON berversi dengan OpenAPI 3.1 dan tipe TypeScript yang dihasilkan dari kontrak.

Frontend hanya memiliki tampilan, interaksi, format tampilan, pilihan yang sudah diotorisasi server, pembatalan permintaan lama dan status jaringan. Frontend tidak menghitung hasil timbang resmi, netto, tara, selisih, ambang kontrol atau nomor transaksi; tidak memutus hak akses, kelayakan master atau keberhasilan penyimpanan. Pemeriksaan input domain berasal dari backend dan tidak menggantikan validasi ulang saat Simpan.

Backend memegang autentikasi, tenant/peran, master yang sah, aturan/validasi, transaksi, penomoran, idempotensi, audit dan integrasi. Lapisan presentation menangani HTTP dan serialisasi; business mengoordinasikan use case dan layanan; persistence menangani repository/DAO. Tidak ada SQL atau akses basis data dalam frontend. Parser dan pembatas yang dipakai handler lama harus dipakai ulang, bukan disalin ke React.

Pada migrasi frontend Barang Masuk, handler penulis Native dan protokol kiriman/luring tetap menjadi satu-satunya penulis resmi. Antrean IndexedDB hanya menyimpan draf dan mengangkut kiriman; keberhasilan hanya berasal dari receipt server. Transisi formulir memakai navigasi penuh selama runtime antrean lama masih mengikat satu formulir per dokumen. Pemulihan luring memakai HTML Native sah per akun, tanpa menyimpan respons JSON atau menyalin nilai ketikan ke cache service worker.

Adapter backend Native merupakan batas kompatibilitas sementara. Migrasi writer Laravel for Rust dilakukan terpisah setelah frontend; tidak ada klaim seluruh backend telah bermigrasi. Halaman dan fallback Native yang tersisa dihapus bertahap setelah paritas serta rollback terbukti, bukan dengan dua penulis atau duplikasi aturan.
