# Pembacaan ekspor Rekap

Ekspor CSV hanya memakai kolom snapshot tiket dan ringkasan pihak native.
Foto, muatan dan langkah timbang tidak dipakai oleh 21 kolom ekspor. Memuat
relasi tersebut secara otomatis menambah query dan materialisasi objek tanpa
mengubah isi file.

`daftar_transaksi` mempertahankan pembacaan relasi sebagai default untuk layar
dan pemanggil lama. Hanya rute CSV meminta `muat_relasi=False`; akses relasi
yang tidak dimuat akan gagal terang-terangan, bukan menambah query tersembunyi.
Filter periode, status, urutan, batas 10.000 baris, snapshot bobot, ringkasan
pengiriman hidup, format waktu dan perlindungan formula CSV tetap native.
Tidak ada perubahan izin, penulis transaksi, perangkat, cache, kontrak API atau
migrasi. Rekap biasa dan SSE tidak berubah.

Uji PostgreSQL: `test_csv_relasi.py` menjaga byte yang sama dengan pembaca
lengkap, ketiadaan query relasi CSV, foto yang tetap tersedia bagi pembaca
default, serta penolakan Operator. `test_batas_laporan_pg.py` menjaga batas,
urutan, nilai/null/presisi, waktu dan peran. Pengukuran lokal memakai data
sintetis dan tidak menyatakan SLA atau latensi produksi.

Rollback cukup memakai kode rilis sebelumnya; tidak ada data atau skema baru
untuk dipulihkan. Metadata build/health Console mengikuti commit aktif lewat
provider existing; tidak ada perubahan kontraknya.
