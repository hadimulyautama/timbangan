# API tiket internal v1

Pintu yang kelak dipakai PadiFlow untuk membaca dan memakai tiket timbang setelah basis datanya dipisah. Tahap 1 hanya menyediakannya: **belum ada pemanggil**, dan layar petugas tidak berubah. Kontrak: `contracts/openapi/tiket-internal-v1.json`.

## Menyalakan

Setel `TERAFLOW_INTERNAL_TOKEN`. Selama kosong, semua alamat menjawab 404. Pemanggil mengirim `X-Internal-Token`, `X-HMU-Company`, dan `X-HMU-Ruang`; ketiganya harus cocok.

## Alamat

| Alamat | Guna | Saat integrasi mati |
| --- | --- | --- |
| `GET /internal/v1/tiket/perubahan?sesudah=&batas=` | Tiket yang berubah sesudah penanda, isi terbaru | Ditolak |
| `GET /internal/v1/tiket/{id}` | Satu tiket, versinya, dan klaim yang hidup | Ditolak |
| `POST /internal/v1/tiket/{id}/klaim` | Pegang tiket: `kunci`, `pemakai`, `versi` | Ditolak |
| `POST /internal/v1/klaim/{kunci}/tercatat` | Catatan PadiFlow sudah tersimpan: `acuan` | Tetap jalan |
| `POST /internal/v1/klaim/{kunci}/lepas` | Catatan tidak jadi atau dibatalkan: `alasan` | Tetap jalan |

Dua yang terakhir tetap jalan supaya pemakaian yang sudah dibuka bisa diselesaikan.

## Aturan klaim

- Satu tiket hanya punya satu klaim hidup (`dipegang` atau `tercatat`). Dijaga kunci baris tiket dan indeks unik.
- `kunci` yang sama untuk tiket yang sama mendapat klaim yang sama. Aman diulang setelah jaringan putus.
- `versi` harus versi terbaru. Bila berubah, jawabannya `VERSI_BERUBAH` dan petugas memeriksa angkanya lagi.
- **Klaim tidak kedaluwarsa sendiri.** Lepas hanya setelah PadiFlow memastikan catatannya tidak ada atau sudah dibatalkan. Kegagalan paling buruk membuat tiket tertahan, bukan stok tercatat dua kali.
- `kunci` yang sudah dilepas tidak bisa dipakai lagi.

Kode penolakan: `TIDAK_ADA`, `TIKET_BATAL`, `TIKET_DITUTUP`, `SUDAH_DIPAKAI`, `VERSI_BERUBAH`, `TIKET_SIBUK`, `KUNCI_DIPAKAI`, `KLAIM_DILEPAS`, `KLAIM_TIDAK_ADA`, `ACUAN_BERBEDA`, `PENANDA_TIDAK_SAH`, `PENANDA_ASING`.

## Versi dan perubahan

- `timbangan_versi_tiket` diisi pemicu basis data atas tiket, muatan, dan penimbangan, siapa pun penulisnya. Perubahan `updated_at` saja tidak dihitung. Versi bisa naik lebih dari satu dalam satu penyimpanan; yang dijanjikan hanya "berubah berarti lebih besar".
- Simpan `penanda` dari jawaban, lalu kirim sebagai `sesudah`. Ulangi selama `lanjut` bernilai `true`. Tiket yang sama bisa muncul lagi; pakai yang versinya terbesar.
- Tiket yang dihapus permanen muncul dengan `dihapus: true` dan `tiket: null`.
- Perubahan ditahan selama ada transaksi lebih lama yang belum selesai **di seluruh server Postgres**, termasuk basis data lain. Akibatnya terlambat, bukan terlewat.
- Bobot dikirim sebagai teks desimal.

## Yang belum dijaga

- Pembatalan, penghapusan, dan koreksi di TeraFlow **belum** melihat klaim. Penjaga lama (`tautan_produksi.py`) tetap berlaku. Klaim ikut menjaga pada tahap 2.
- Karena itu token jangan disetel di produksi sebelum tahap 2 dan 3 siap.

## Saat basis data dipindah (tahap 7)

Kolom `xid` memakai nomor transaksi server Postgres asal. Di server baru nomornya mulai dari awal, sehingga perubahan lama akan tertahan terus. Sesudah memulihkan data, sebelum layanan menyala:

```sql
UPDATE timbangan_versi_tiket SET xid = txid_current();
```

Setelah itu PadiFlow mulai menyalin dari awal dengan `sesudah` kosong.

## Mundur

Kode lama aman berjalan di atas skema 0053; pemicunya tetap mengisi versi. `/health` kode lama akan menyebut skema tidak selaras. Migrasi 0053 bisa diturunkan selama tabel klaim masih kosong.
