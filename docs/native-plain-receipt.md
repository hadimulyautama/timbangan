# Receipt HTML Native Barang Masuk reguler

Paket kompatibilitas ini menutup pengulangan audit pada Simpan sementara HTML biasa. Transport tidak diubah menjadi antrean. Native tetap satu-satunya penulis baru untuk timbang pertama dan sementara plain; Selesai reguler yang sudah memakai Rust tetap pada jalurnya. Tidak ada skema, perhitungan, perangkat, stok atau kontrak PadiFlow baru.

## Cakupan

Hanya MASUK/DUA_KALI reguler, supplier tersimpan, lima komoditas internal GABAH_BASAH, GABAH_KERING, BERAS_PK, BROKEN_MASUK dan BERAS_MASUK; UUID intent kanonis, tanpa jasa/partai/batch/pengiriman/transfer/binding siklus atau pointer integrasi yang terdeteksi. Bentuk di luar guard tetap memilih layanan lama sebelum reservasi receipt. Kiriman dengan X-Timbangan-Kiriman sepenuhnya memakai protokol antrean existing.

Ketiadaan UUID dan key historis non-UUID tetap kompatibel melalui Native lama. Tidak mengarang identitas dari nama/pelat/tanggal/angka dan tidak mengklaim jalur tanpa identitas menjadi idempoten. Nomor resmi tetap dialokasikan layanan Native, bukan formulir.

## Satu transaksi dan satu intent

Tabel timbangan_kiriman existing menyimpan key, actor, route, sidik dan jawaban kanonis. INSERT ON CONFLICT RETURNING membedakan reservasi milik request sendiri dari receipt pending yang sudah ada; request lain menunggu constraint. Handler/layanan yang sama dipanggil dengan komit=False melalui state kiriman existing. Nomor, master baru, tiket, muatan, audit, proses bersama dan jawaban receipt commit bersama; tidak ada penulis kedua.

Empat retry key/payload identik hanya satu tiket dan satu audit aksi. Intent baru tetap berbeda walau angka sama. Key berbeda pada timbang pertama tetap mendapat nomor resmi berbeda. Payload atau actor berbeda pada key commit ditolak; status final/tara/angka pertama tidak diganti oleh replay.

Untuk sementara, snapshot tiket/muatan dibaca sebelum reservasi dan diperiksa ulang di bawah FOR UPDATE. Native dan Rust existing memakai urutan receipt lalu lock tiket; layanan pertama mempertahankan advisory lock key. Recheck pemilik tiket pertama sesudah layanan Native mencegah adopsi key milik aktor lain saat berlomba dengan penulis lama.

## Formulir baru dan kiriman lama

Formulir Native reguler kedua membawa native_receipt_proof opsional. Isinya versi snapshot dan segel yang terikat pada key, actor/peran, scope server dan route; memakai kunci sesi existing tanpa akses/rahasia baru. Perubahan snapshot atau segel tidak sah ditolak409. Replay receipt diperiksa sebelum versi formulir, sehingga retry hasil commit tetap sah meski tiket kemudian berubah.

Kiriman #95 plain yang sudah menyimpan angka kedua tetapi tidak punya receipt tidak dapat dibuktikan key→audit-nya. Tanpa proof dan ketika angka kedua sudah ada, server menahan503 untuk pemeriksaan; tidak membuat receipt keberhasilan, tidak menambah audit, tidak membuat key/tiket pengganti, dan tidak menyediakan tombol retry buta. Ini bukan bukti tiket produksi ganda. Formulir lama yang belum pernah menyimpan angka kedua masih dapat memulai receipt saat angka kedua kosong. Formulir segar diperlukan untuk aksi baru setelah pemeriksaan, bukan untuk mengganti ACK yang belum pasti.

Legacy first yang memang sudah memiliki kunci_kiriman menggunakan comparator Native asli, kemudian dapat mendapat receipt tanpa menambah pengukuran/audit; bukan pencocokan fuzzy. Klien lama tanpa UUID tetap pada kontrak lamanya.

## ACK hilang dan rollback

Galat pada batas commit ditampilkan sebagai konfirmasi belum diketahui. Halaman503 mempertahankan action, key dan seluruh payload asal. Tombol mencoba kiriman yang sama membaca receipt setelah commit; tidak memanggil penulis lain atau merotasi key. Template recovery Rust yang lama tetap bekerja tanpa argumen opsional baru.

TERAFLOW_NATIVE_PLAIN_RECEIPT default1. Nilai0 tetap membaca/replay receipt commit, tetapi menahan intent Native baru pada scope ini; tidak kembali ke penulis plain lama yang mengabaikan receipt. Health X-TeraFlow-Native-Plain-Receipt menyebut native-ready atau replay-only. Flag ini bukan sakelar perubahan antrean.

Setelah receipt sementara plain aktif, source/image #95 bukan lantai rollback yang aman: ia mengabaikan receipt plain. Rollback aman memakai kode Native kompatibel ini dengan flag replay-only, menjaga skema0052 dan data. Source #95 tetap dapat membaca/replay receipt yang sama melalui protokol antreannya yang sudah ada, tetapi itu bukan izin mengubah kiriman plain menjadi antrean atau klaim rollback plain #95 aman.

Paket ini memiliki nilai mandiri: mencegah audit ganda pada intent HTML baru dan memperjelas ACK lama yang tidak dapat dibuktikan. Ia menjadi lantai Native kompatibel sebelum writer Rust plain diaktifkan pada paket lanjutan; tidak langsung menghapus guard antrean Rust atau fallback.

## Bukti terarah

scripts/rust_save/native_plain_entry.py melalui runner PostgreSQL disposable existing memeriksa lima varian, Native/Rust parity hingga selesai, key/nomor, retry/paralel, konflik/versi, ACK commit, rollback seluruh unit termasuk master baru, izin dua perusahaan/aktor, Native ketika sidecar mati, pending receipt, source #95, legacy tanpa UUID serta pointer retur sumber yang tetap memakai Native lama.

Fase browser memakai Chromium no-JS390/1280 dari formulir sampai Detail/Riwayat dengan retry ACK; recovery mengirim antrean exact source #95 yang dibuat offline dalam tab/origin/key sama sesudah update. Perangkat/iPhone/printer fisik tidak diklaim. Hanya fixture sintetis milik runner; no full CI atau transaksi produksi. Perhitungan, UI normal/aset/sidebar, antrean perangkat serta PF stock/order/receipt tidak diubah.
