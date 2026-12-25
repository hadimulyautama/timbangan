# API tiket internal v1

Pintu PadiFlow untuk membaca dan memakai tiket timbang. Kontrak: `contracts/openapi/tiket-internal-v1.json`.

## Menyalakan

Setel `TERAFLOW_INTERNAL_TOKEN`. Selama kosong, semua alamat menjawab 404. Pemanggil mengirim `X-Internal-Token`, `X-HMU-Company`, dan `X-HMU-Ruang`; ketiganya harus cocok.

## Alamat

| Alamat | Guna | Saat integrasi mati |
| --- | --- | --- |
| `GET /internal/v1/tiket/{id}` | Satu tiket, versinya, dan klaim yang hidup | Ditolak |
| `POST /internal/v1/tiket/{id}/klaim` | Pegang tiket: `kunci`, `pemakai`, `versi` | Ditolak |
| `POST /internal/v1/pemakaian` | Keadaan terakhir pemakaian tiket menurut PadiFlow, sampai 200 sekali kirim | Tetap jalan |
| `GET /internal/v1/pemakaian` | Klaim PadiFlow yang masih hidup di sini | Tetap jalan |
| `GET /internal/v1/sambungan` | Bukti token cocok, kelengkapan laporan, dan sidik basis data | Tetap jalan |

Laporan tetap jalan supaya pemakaian yang sudah dibuka bisa diselesaikan. Perubahan data tiket sampai ke PadiFlow lewat salinan, lihat [basis-data-sendiri.md](basis-data-sendiri.md).

## Aturan klaim

- Satu tiket hanya punya satu klaim hidup (`dipegang` atau `tercatat`). Dijaga kunci baris tiket dan indeks unik.
- `kunci` yang sama untuk tiket yang sama mendapat klaim yang sama. Aman diulang setelah jaringan putus.
- `versi` harus versi terbaru. Bila berubah, jawabannya `VERSI_BERUBAH` dan petugas memeriksa angkanya lagi.
- **Klaim tidak kedaluwarsa sendiri.** Lepas hanya setelah PadiFlow memastikan catatannya tidak ada atau sudah dibatalkan. Kegagalan paling buruk membuat tiket tertahan, bukan stok tercatat dua kali.
- `kunci` yang sudah dilepas tidak bisa dipakai lagi.

Kode penolakan: `TIDAK_ADA`, `TIKET_BATAL`, `TIKET_DITUTUP`, `SUDAH_DIPAKAI`, `VERSI_BERUBAH`, `TIKET_SIBUK`, `KUNCI_DIPAKAI`, `KLAIM_DILEPAS`.

## Laporan pemakaian

PadiFlow memakai `tiket/{id}/klaim` sebelum menyimpan catatan, lalu `pemakaian` untuk semua perubahan sesudahnya.

- Satu baris: `kunci`, `tiket_id`, `pemakai`, `keadaan` (`dipegang`, `tercatat`, `dilepas`), `acuan`, `rincian`, `pelaku`. Jawabannya per kunci: `ok`, `bentrok`, `sibuk`, `tiket_tidak_ada`. Aman diulang.
- `pelaku` adalah pengguna PadiFlow dan masuk ke jejak audit bila tiketnya ikut berubah.
- `rincian` memuat yang perlu diketahui pos timbang: `curah` dan `supplier_id`/`pelanggan_id` (retur tanpa karung), `produk` (bobotnya sudah jadi stok), `bersama`, `penerima`, `barang` (ringkasan kiriman).
- Dua hal mengubah tiketnya, dan yang mengubah tetap TeraFlow: `tutup_paksa` pada `penolakan` menutup tiket yang masih terbuka; `pelanggan_id` pada `pengiriman` mengisi pelanggan yang masih kosong.
- `hidup` = jumlah klaim hidup menurut PadiFlow, hanya dikirim bila tak ada laporan tertunda. Jawaban `cocok` membuktikan kedua catatan sama; `/sambungan` menyebutnya `penjaga: klaim`.

## Yang ditahan klaim

TeraFlow tidak membaca tabel PadiFlow. Seluruh penjaga (`klaim/business/penjaga.py`) menjawab dari klaim.

| Tindakan | Ditolak bila |
| --- | --- |
| Batal, tutup paksa, koreksi identitas | Ada klaim hidup, kecuali pengajuan retur yang barangnya belum bergerak |
| Ganti pihak atau jenis barang | Ada klaim hidup |
| Hapus permanen | Ada klaim hidup, atau pernah ada penerimaan, penolakan, atau retur supplier |

Tiket dengan `pengiriman_pk_id` selalu ditolak. Akibatnya: tiket yang penerimaannya dibatalkan di PadiFlow boleh dibatalkan (VOID) tetapi tidak boleh dihapus permanen, dan tiket retur supplier yang barangnya sudah keluar tidak boleh dibatalkan. Pesannya menyebut kode catatan PadiFlow.

Header `X-TeraFlow-Klaim` pada `/health` berisi `penjaga=klaim; hidup=<jumlah tiket yang sedang dipakai>`.

## Versi

- `timbangan_versi_tiket` diisi pemicu basis data atas tiket, muatan, dan penimbangan, siapa pun penulisnya. Perubahan `updated_at` saja tidak dihitung. Versi bisa naik lebih dari satu dalam satu penyimpanan; yang dijanjikan hanya "berubah berarti lebih besar".
- Tiket yang dihapus permanen dijawab dengan `dihapus: true` dan `tiket: null`.
- Bobot dikirim sebagai teks desimal.

## Saat basis data dipindah

Lihat [basis-data-sendiri.md](basis-data-sendiri.md). `scripts/pindah_basis.py` menyetel ulang nomor transaksi di `timbangan_versi_tiket`, karena server baru menghitung dari awal.

## Mundur

Skemanya tidak berubah sejak 0056, jadi kode rilis sebelumnya aman dijalankan lagi. Tabel `timbangan_klaim_selisih` tinggal sebagai riwayat masa peralihan dan tidak ditulis lagi.
