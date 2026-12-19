# Partai MASUK HTML tanpa antrean

Paket ini melengkapi dua alur standar mandiri pada basis #103: komoditas internal GABAH_BASAH/GABAH_KERING/BERAS_PK/BROKEN_MASUK/BERAS_MASUK dan hasil samping aktif Menir/Bekatul/Reject/HS. Menggunakan unit Rust create/append/finish/add_finish existing; tidak membuat alur atau penulis stok baru. Scope MASUK/PARTAI, supplier tersimpan sah, satu muatan dan baris berurutan, tanpa jasa/pelanggan/batch/pengiriman/transfer/tautan. Partai KELUAR dan integrasi PadiFlow tetap existing di luar paket.

## Alur dan angka

HTML mendukung satu/beberapa bobot awal, Simpan sementara, beberapa bobot tambahan, Selesai tanpa bobot baru, tambah bobot sekaligus Selesai dan Langsung Selesai saat membuat tiket. Semua baris dan audit kanonis commit bersama receipt atau seluruhnya batal, termasuk nomor resmi. Bobot identik pada baris berbeda tetap sah; dua intent berbeda tidak digabung berdasarkan angka/supplier/tanggal. Nomor tetap dijatah server, bukan nomor perkiraan di dua formulir.

Parsing/satuan kg, karung, kapasitas timbangan kecil, snapshot aturan, urutan dan pembulatan simpan NUMERIC mengikuti Native. Raw input beberapa desimal pada audit tidak disamakan dengan setiap baris tersimpan. Jumlah dan finalisasi memakai urutan flush/rounding yang sama. Audit first/grouped append/final masing-masing satu per tahap logis Native, bukan memaksa seluruh satu kiriman multi-tahap menjadi satu baris audit. Alias kendaraan/sopir tidak diciptakan pada Partai yang memang tidak memakainya.

Simpan sementara tanpa bobot baru memakai mode metadata-only pada unit append yang sama, hanya untuk HTML yang didukung. Menjaga atau memperbarui karung sesuai form existing, tidak menciptakan baris, bobot total, proses atau audit timbang palsu. Antrean tanpa bobot tetap perilaku existing Native. Cetak/tanda terima menggunakan renderer existing setelah Selesai; membaca pilihan cetak tidak mengirim ke printer atau menulis stok.

Form HTML/no-JS satu kolom tetap dapat mengulang kunjungan tambah bobot. Tambah beberapa kolom di UI memakai JavaScript dan antrean existing; API HTML tetap mempertahankan field berulang bila dikirim klien sah. Tidak mematikan antrean untuk memperbesar cakupan.

## Receipt, versi dan fallback

TERAFLOW_RUST_PLAIN_PARTAI serta TERAFLOW_NATIVE_PLAIN_PARTAI_RECEIPT default1. Empat capability partai_{create,append,finish,add_finish}_plain_v1 ditambahkan pada flag/capability unit/varian/multi/batch existing. Health X-TeraFlow-Plain-Partai-Writer siap hanya bila seluruh guard paket siap; X-TeraFlow-Native-Plain-Partai-Receipt membedakan Native-ready dari replay-only. Marker plain_partai hanya queued=false, tidak boleh bercampur keluarga lain. Antrean tetap JSON dan wire lama.

UUID, akun/tenant/role, route, payload dan capture mengikuti receipt existing. Reservasi baru dibedakan dari receipt pending milik request lain; pending tidak diadopsi diam-diam. Proof snapshot HTML meliputi tiket/muatan/semua baris dan aktor/key/jalur/perusahaan; diperiksa sebelum konversi UTC untuk rencana SQL. Snapshot SQL/CAS tetap UTC. Bobot dan waktu fisik tidak diganti hanya karena representasi zona waktu berbeda.

Writer memeriksa lagi auth dan snapshot/tautan di dalam transaksi setelah lock. Balapan tambah/tutup membuat satu rencana stale ditolak409, bukan ditimpa atau dicoba otomatis sebagai intent baru. Operator meninjau tiket sebelum aksi berikutnya. Fallback hanya sebelum RPC. Sesudah hasil ambigu: tahan dan gunakan receipt/kunci sama; tidak ada writer kedua atau kunci pengganti. Receipt selesai dapat dibaca ulang setelah finalisasi/pembatalan tanpa menghidupkan kembali tiket.

Native fallback menggunakan handler/perhitungan existing, request.state internal yang sudah ada dan komit=False untuk semua tahap. Receipt disahkan sekali bersama seluruh perubahan; tidak berpura-pura membuat kiriman antrean atau mempercayai marker dari header pengguna. UUID kosong/nonkanonis dan scope lama di luar guard tetap Native legacy, tidak diklaim idempoten oleh paket ini.

## Klien lama dan lantai rollback

Source/image103 dapat mengabaikan receipt HTML Partai; bukan rollback writer aman setelah mode baru aktif. Lantai rollback adalah kode/image kompatibel paket ini dengan flag Rust0, mempertahankan skema0052, nomor, seluruh baris, audit dan receipt. Native flag0 menahan intent baru dalam guard dan tetap membaca hasil tersimpan. Lantai Retur103, Titipan/Transfer102 dan Bebas101 tidak diturunkan. Tidak ada migrasi skema, backfill atau penghapusan histori.

Form HTML lama tanpa proof lanjutan tidak dapat membuktikan apakah sebuah aksi sudah terkirim. First UUID yang sudah mempunyai tiket legacy tetapi tanpa receipt juga tidak diadopsi buta karena jalur lama dapat sudah commit sebagian/semua baris. Tahan dengan akses Periksa hasil tiket, tanpa tombol retry buta, tanpa rotasi key/tiket. Meninjau tiket dan membuka form baru memperoleh proof untuk aksi baru pada tiket yang sama. Form pertama lama yang belum pernah dikirim tetap dapat diproses; tab antrean lama mengirim capture dan key yang sama setelah update, tanpa reset storage atau reinstall.

## Cakupan dan batas

20/20 alur standar mandiri berarti sepuluh keluarga × dua transport existing, dengan definisi inventaris yang sama; bukan seluruh aplikasi Rust. React formulir penuh tetap 7/10 keluarga dan tahap pertama 3/10, HTML tetap template Native. Koreksi/pembatalan/penghapusan baris, sesi/otorisasi/perhitungan, klien tanpa UUID/di luar guard, perangkat, Partai KELUAR dan integrasi tertaut tetap dicatat terpisah.

Bukti delta memakai PostgreSQL disposable dua perusahaan dan browser 390/1280; bukti identik lama dipakai ulang. Tidak ada transaksi uji Beta/produksi, full CI, akses/biaya baru, perubahan stok atau kontrak bersama. Tidak mengklaim pengujian Safari/iPhone/timbangan/printer fisik. Fixture tes dibersihkan dan bukti privat disimpan sebelum rilis dinyatakan terverifikasi.
