# Cakupan migrasi per alur operator

Basis audit: source produksi #105, bcd6b4559575df46a5e6ef80cf169114afdfcdb0. Tabel sesudah paket UI dua Retur manual ini hanya berlaku ketika guard/capability/flag masing-masing siap. Ini inventaris source yang telah dikirim, bukan perkiraan dari jumlah PR atau persentase baris kode.

## Definisi hitungan

Satu alur = satu keluarga operasional + mode timbang + transport, dengan kontrak pertama → Simpan sementara bila ada → Selesai → Detail/Riwayat. Sekali memang langsung selesai dan tidak mempunyai timbang kedua. Komoditas dalam satu kontrak digabung; Sekali dan Dua Kali dipisah. Ada sepuluh keluarga mandiri di tabel, masing-masing dua transport existing, sehingga katalog standar ini berisi 20 alur.

R = seluruh penulisan timbang standar di alur itu memakai unit Rust dengan guard yang dipublikasikan. N = masih Native. Identitas/master tersimpan atau baru hanya dihitung bila writer keluarga tersebut memang mendukungnya; klien tanpa UUID, pihak free-text dan pengecualian guard tetap dicatat terpisah, tidak dihapus dari status keseluruhan aplikasi.

| Keluarga mandiri (tidak tertaut) | Formulir utama React | Rust antrean #105 | Rust HTML tanpa antrean #105 | Sesudah paket ini: antrean / HTML |
|---|---|---|---|---|
| Barang Masuk reguler internal, Dua Kali, lima kode internal | Pertama + kedua | R | R | R / R |
| Barang Masuk reguler hasil samping, Dua Kali, master aktif Menir/Bekatul/Reject/HS | Pertama + kedua | R | R | R / R |
| Barang Masuk Jasa/Titipan, Dua Kali, pelanggan tersimpan tanpa pesanan | Pertama + kedua | R | R | R / R |
| Jasa Timbang Bebas, Sekali, pelanggan tersimpan | Pertama langsung selesai | R | R | R / R |
| Jasa Timbang Bebas, Dua Kali, pelanggan tersimpan | Pertama + kedua | R | R | R / R |
| Transfer Internal manual G1→G2, Dua Kali | Pertama + kedua React (manual mandiri) | R | R | R / R |
| Retur Masuk manual pelanggan, Dua Kali | Pertama + kedua React (manual mandiri) | R | R | R / R |
| Retur Keluar manual supplier, Dua Kali | Pertama + kedua React (manual mandiri) | R | R | R / R |
| Partai Kecil MASUK internal, lima kode; satu/beberapa berat | Buat + lanjut React | R | R | R / R |
| Partai Kecil MASUK hasil samping aktif; satu/beberapa berat | Buat + lanjut React | R | R | R / R |

Writer Rust standar: #105 = 20/20 alur; paket UI ini tetap 20/20 alur standar mandiri. Kedua kelompok Partai MASUK HTML memakai Rust untuk pembuatan satu/beberapa bobot awal, Simpan sementara dengan/tanpa bobot baru, tambah bobot dan langsung Selesai maupun Selesai tanpa bobot tambahan. Kesepuluh jalur antrean tetap Rust. Pencapaian 20/20 bukan pernyataan seluruh TeraFlow selesai bermigrasi.

React: tersedia untuk semua tahap formulir utama pada 10/10 keluarga standar mandiri di atas, sebelumnya #105 adalah 8/10 lengkap dan dua Retur baru tahap pertama. Ini menutup katalog formulir standar mandiri, bukan seluruh UI TeraFlow atau integrasi tertaut. Detail/Riwayat menggunakan komponen bersama. Formulir HTML/no-JS tetap Native dari sisi tampilan meski penulisnya Rust. Mode tampilan dan penulis adalah dua sumbu berbeda; beralih React tidak berarti transaksi sudah Rust. Aktifnya setiap flag React pada suatu sesi produksi harus dibuktikan dari route/sesi; keberadaan aset atau header writer saja tidak cukup. Audit ini tidak membuka sesi operator produksi atau membaca nilai rahasia environment.

## Sumber yang menentukan tabel

- Route nyata: app/timbangan/routes/pos.py (pilih/timbang/jasa/partai/tiket) dan frontend/src/app/main.tsx.
- Form pertama: app/timbangan/{barang_masuk,jasa_masuk,jasa_timbang,transfer_ui,retur_masuk,partai_form}/presentation/controllers.py.
- Form kedua React: app/timbangan/timbang_kedua/business/services.py:supported; inbound reguler/Jasa, BEBAS Dua Kali, serta Transfer manual G1→G2 sesuai policy existing pada tiket terbuka/aktif tanpa tautan. Dua Retur manual juga memakai policy writer existing. `supported_context` memastikan Transfer/Retur PostgreSQL tidak memiliki pointer integrasi; lintasan legacy, Retur tertaut/curah pengajuan dan aturan khusus tetap Native.
- Writer pertama: masing-masing write/first.py, jasa_timbang/write/{writer,first_two}.py dan partai_form/write/create.py.
- Writer lanjutan: timbang_kedua/write/writer.py serta partai_form/write/{writer,finish,add_finish}.py.
- Receipt HTML: barang_masuk/write/native_plain.py, jasa_timbang/write/plain.py, mandiri_plain.py, retur_masuk/write/plain.py serta partai_form/write/plain.py.
- Scope server: backend/src/business/models/{first_incoming,first_jasa,first_bebas_two,simpan_sekali,simpan_kedua,partai_create,transfer_manual,return_incoming,return_outgoing}.rs; gate tidak disimpulkan hanya dari nama UI.

## Curah, kompatibilitas dan integrasi di luar denominator

Karung/curah mengikuti snapshot aturan dan bentuk yang ditawarkan keluarga tersebut. Hasil samping reguler karung/curah telah dibuktikan paket terdahulu; paket Partai ini mempertahankan setiap baris kg, pembulatan simpan NUMERIC, total kanonis dan aturan karung. Tidak menambah curah Partai KELUAR atau mengganti hasil ukur. Partai mempertahankan baris berat dan aturan karung existing; multi-input adalah varian satu kontrak, bukan alur tambahan untuk menaikkan angka progres.

Native aktif tetap diperlukan untuk UUID yang hilang/nonkanonis, klien lama, pihak belum tersimpan, pilihan di luar guard/master, backdating khusus dan fallback sebelum RPC. Koreksi, pembatalan, pemeriksaan, sesi/otorisasi, validasi/perhitungan kanonis serta perangkat bukan dianggap sudah diganti hanya karena writer standar Rust. Simpan sementara Partai tanpa bobot baru dapat mempertahankan tiket/karung lewat unit Rust existing dengan mode metadata-only: tidak menciptakan bobot, total ukur atau audit timbang. Penghapusan/koreksi baris tetap layanan Native administratif existing.

Pengiriman bersiklus, pengiriman tertaut, Retur tertaut, Transfer PK, Partai KELUAR dan koreksi lintas aplikasi dicatat sebagai kelompok integrasi terpisah yang belum dinilai lengkap Rust ujung-ke-ujung. Route komoditas KELUAR biasa mengarah ke PENGIRIMAN; itu bukan banyak alur mandiri yang boleh dihitung selesai. Kontrak PadiFlow, sumber bobot normatif, hasil fisik TeraFlow, aturan tiket serta stok/receipt tidak diubah paket ini.

Status keseluruhan yang jujur: 20/20 pada katalog standar mandiri setelah paket ini, ditambah kelompok integrasi/legacy/aksi administratif yang masih harus diaudit sebelum dapat menjadi denominator lengkap seluruh produk. Jangan menyebut seluruh aplikasi selesai: sisa React, legacy, perangkat, aksi administratif dan integrasi tertaut tetap harus dibuktikan secara terpisah.
