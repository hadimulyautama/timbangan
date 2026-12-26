# TeraFlow di basis datanya sendiri

Sampai 0055 TeraFlow menumpang di Postgres milik PadiFlow. Sejak 26 Desember
2026 ia memakai Postgres sendiri (`Postgres-TeraFlow`). Kedua aplikasi hanya berbicara lewat API; tidak ada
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

## Basis data lama

HMU dipindahkan sekali dengan `scripts/pindah_basis.py`, yang sudah dihapus
sesudah selesai; terakhir ada di komit `43f0de25`. Tabel `timbangan_*` di
basis data PadiFlow kini salinan milik PadiFlow dan dipagari. TeraFlow menolak
menyala bila `DATABASE_URL` menunjuk ke sana (`scripts/siapkan_skema.py`).
Tidak ada jalan kembali ke basis data lama: tiket baru hanya ada di yang baru.

## Perusahaan baru

Belum bisa dimulai dari Postgres TeraFlow yang benar-benar kosong: migrasi
0022 menambah kolom pada `suppliers`, tabel buatan migrasi PadiFlow. Sampai itu
dibereskan, jalannya: jalankan migrasi PadiFlow lalu TeraFlow di satu Postgres,
kemudian pindahkan dengan skrip dari komit `43f0de25`.
