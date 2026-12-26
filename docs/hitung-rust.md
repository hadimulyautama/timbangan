# Rumus timbang di Rust

Rumusnya ada di `backend/src/business/services/hitung.rs`. Selama peralihan,
`app/timbangan/logic.py` masih dipakai penyimpan Python, jadi keduanya harus
menghasilkan angka dan kalimat yang sama. `tests/pg/test_hitung_rust.py`
membandingkannya. Ubah rumus di kedua tempat sekaligus, atau tidak sama sekali.

## Yang sudah memakai Rust

- Pratinjau timbang kedua dan pratinjau koreksi. Bila Rust tidak menjawab,
  Python menghitung; header `X-TeraFlow-Hitung` pada pratinjau timbang kedua
  menyebut mana yang dipakai.

Penyimpan belum: Python masih menghitung dan Rust menyimpan rencananya.

## Memantau peralihan lewat `/health`

| Header | Isi |
|---|---|
| `X-TeraFlow-Hitung` | Setiap tiket selesai dihitung ulang sekali di kedua bahasa saat aplikasi menyala. `beda` harus 0. |
| `X-TeraFlow-Penulis` | `arah.aksi=lewat Python/semua` selama 30 hari terakhir. |

Angkanya dari kolom `timbangan_audit.penulis`. Baris sebelum kolom itu ada
bernilai kosong dan tidak dihitung.

Penyimpan Python sebuah aksi boleh dihapus sesudah angka kirinya tetap 0 selama
aksi itu memang dipakai. `belum-ada` atau penyebut kecil bukan bukti.

## Angka antar proses

Float dikirim sebagai teks. Pembaca JSON boleh meleset satu bit terakhir, dan
satu bit cukup untuk memindahkan angka di batas pembulatan.
