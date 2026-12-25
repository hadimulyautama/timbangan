# TeraFlow di basis datanya sendiri

Sampai 0055 TeraFlow menumpang di Postgres milik PadiFlow. Sejak 0056 ia bisa
memakai Postgres sendiri. Kedua aplikasi hanya berbicara lewat API; tidak ada
SQL yang menyeberang.

## Siapa memiliki apa

| Data | Pemilik | Di aplikasi sebelah |
| --- | --- | --- |
| Tiket, bobot, partai, riwayat koreksi, akun pos timbang | TeraFlow | salinan baca-saja di PadiFlow |
| Supplier, pelanggan, gudang, silo, pengguna, akses, pengiriman, perjalanan PK | PadiFlow | salinan baca-saja di TeraFlow |
| Tara kemasan, daftar kendaraan | TeraFlow | PadiFlow boleh menambah yang belum ada |

Daftar lengkapnya di `app/timbangan/salinan/aturan.py`. Harga dan sandi pos
timbang tidak pernah dikirim. Salinan ditarik setiap dua detik, dan juga saat
itu juga sebelum bobot dipakai untuk mencatat stok. Tabel salinan dipagari:
menulisnya ditolak basis data.

Yang tetap berjalan saat aplikasi sebelah mati: masuk dengan akun terakhir yang
diketahui, menimbang, dan semua laporan. Yang ditahan: menerima barang bertiket
di PadiFlow, ganti sandi akun bersama dari TeraFlow, dan membatalkan tiket yang
sudah dipakai.

## Memeriksa

`/health` kedua aplikasi mengirim `X-TeraFlow-Salinan` / `X-PadiFlow-Salinan`:

    terpisah; basis=0878e0ef798a; padiflow=c5e496c893a6; umur=1s; galat=0; selisih=0

`basis` adalah sidik basis datanya. Dua sidik yang berbeda berarti dua basis
data yang berbeda; `satu-basis` berarti masih menumpang. `galat=0; selisih=0`
berarti salinannya lengkap. `umur` yang terus naik berarti sambungannya putus.

## Memindahkan

Syarat: `/health` PadiFlow menyebut `penjaga=klaim` dan kedua aplikasi sudah
memakai rilis dengan skema 0056 (TeraFlow) dan 0145 (PadiFlow).

1. Buat cadangan Postgres yang sekarang.
2. Buat layanan Postgres baru yang kosong di proyek yang sama. Versinya tidak
   boleh lebih tua daripada yang sekarang.
3. Pilih waktu tanpa truk di timbangan. Penyimpanan tiket ditahan selama
   penyalinan.
4. Di layanan TeraFlow, setel `TERAFLOW_DATABASE_URL` sebagai rujukan ke
   `DATABASE_URL` Postgres baru. `DATABASE_URL` yang lama JANGAN diubah dulu:
   itulah sumber salinannya. Terapkan.
5. `scripts/pindah_basis.py` berjalan sebelum server menyala: menahan penulisan,
   menyalin, mencocokkan jumlah dan isi baris, nomor urut, indeks, pemicu, dan
   ikatan, mencoba menulis, lalu memagari tabel TeraFlow di basis data lama.
6. Periksa kedua `/health` seperti di atas.

Bila salah satu langkah gagal, server baru tidak menyala, basis data lama belum
dipagari, dan Railway tetap menjalankan server sebelumnya. Sebabnya tertulis di
log deploy pada baris `[pindah]`. Hapus variabelnya atau perbaiki, lalu ulangi.

## Kembali

Hanya bisa selama belum ada tiket yang dibuat atau diubah di basis data baru:
setel `TERAFLOW_KEMBALI=ya` (biarkan `TERAFLOW_DATABASE_URL`), terapkan. Bila
sudah ada, skrip menolak dan menyebut jumlahnya, karena kembali akan
menghilangkannya.

Menghapus `TERAFLOW_DATABASE_URL` begitu saja sesudah pindah juga ditolak:
server tidak mau menyala di atas basis data yang sudah ditinggalkan.
