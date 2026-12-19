# Cakupan migrasi per alur operator

Basis audit: source produksi #102, eb049291cbd337cc26ab0d6472f16cb6ad590b25. Tabel sesudah paket Retur HTML ini hanya berlaku ketika guard/capability/flag masing-masing siap. Ini inventaris source yang telah dikirim, bukan perkiraan dari jumlah PR atau persentase baris kode.

## Definisi hitungan

Satu alur = satu keluarga operasional + mode timbang + transport, dengan kontrak pertama → Simpan sementara bila ada → Selesai → Detail/Riwayat. Sekali memang langsung selesai dan tidak mempunyai timbang kedua. Komoditas dalam satu kontrak digabung; Sekali dan Dua Kali dipisah. Ada sepuluh keluarga mandiri di tabel, masing-masing dua transport existing, sehingga katalog standar ini berisi 20 alur.

R = seluruh penulisan timbang standar di alur itu memakai unit Rust dengan guard yang dipublikasikan. N = masih Native. Identitas/master tersimpan atau baru hanya dihitung bila writer keluarga tersebut memang mendukungnya; klien tanpa UUID, pihak free-text dan pengecualian guard tetap dicatat terpisah, tidak dihapus dari status keseluruhan aplikasi.

| Keluarga mandiri (tidak tertaut) | Formulir utama React | Rust antrean #102 | Rust HTML tanpa antrean #102 | Sesudah paket ini: antrean / HTML |
|---|---|---|---|---|
| Barang Masuk reguler internal, Dua Kali, lima kode internal | Pertama + kedua | R | R | R / R |
| Barang Masuk reguler hasil samping, Dua Kali, master aktif Menir/Bekatul/Reject/HS | Pertama + kedua | R | R | R / R |
| Barang Masuk Jasa/Titipan, Dua Kali, pelanggan tersimpan tanpa pesanan | Pertama + kedua | R | R | R / R |
| Jasa Timbang Bebas, Sekali, pelanggan tersimpan | Pertama langsung selesai | R | R | R / R |
| Jasa Timbang Bebas, Dua Kali, pelanggan tersimpan | Pertama + kedua | R | R | R / R |
| Transfer Internal manual G1→G2, Dua Kali | Pertama React; kedua Native | R | R | R / R |
| Retur Masuk manual pelanggan, Dua Kali | Pertama React; kedua Native | R | N | R / R |
| Retur Keluar manual supplier, Dua Kali | Pertama React; kedua Native | R | N | R / R |
| Partai Kecil MASUK internal, lima kode; satu/beberapa berat | Buat + lanjut React | R | N | R / N |
| Partai Kecil MASUK hasil samping aktif; satu/beberapa berat | Buat + lanjut React | R | N | R / N |

Writer Rust standar: #102 = 16/20 alur (80%); paket ini = 18/20 alur (90%). Dua HTML yang tersisa masih Native: dua kelompok Partai MASUK. Sepuluh jalur antrean telah memiliki writer Rust pada scope standarnya. Hitungan ini bukan klaim 90% seluruh TeraFlow atau semua kombinasi data/aksi telah Rust.

React: tersedia untuk semua tahap formulir utama pada 7/10 keluarga di atas, dan baru tahap pertama pada 3/10 (Transfer/dua Retur). Detail/Riwayat menggunakan komponen bersama. Formulir HTML/no-JS tetap Native dari sisi tampilan meski penulisnya Rust. Mode tampilan dan penulis adalah dua sumbu berbeda; beralih React tidak berarti transaksi sudah Rust. Aktifnya setiap flag React pada suatu sesi produksi harus dibuktikan dari route/sesi; keberadaan aset atau header writer saja tidak cukup. Audit ini tidak membuka sesi operator produksi atau membaca nilai rahasia environment.

## Sumber yang menentukan tabel

- Route nyata: app/timbangan/routes/pos.py (pilih/timbang/jasa/partai/tiket) dan frontend/src/app/main.tsx.
- Form pertama: app/timbangan/{barang_masuk,jasa_masuk,jasa_timbang,transfer_ui,retur_masuk,partai_form}/presentation/controllers.py.
- Form kedua React: app/timbangan/timbang_kedua/business/services.py:supported; hanya inbound reguler/Jasa serta BEBAS Dua Kali pada tiket terbuka/aktif, tanpa tautan. Transfer/Retur tidak ditambahkan ke predicate ini.
- Writer pertama: masing-masing write/first.py, jasa_timbang/write/{writer,first_two}.py dan partai_form/write/create.py.
- Writer lanjutan: timbang_kedua/write/writer.py serta partai_form/write/{writer,finish,add_finish}.py.
- Receipt HTML: barang_masuk/write/native_plain.py, jasa_timbang/write/plain.py mandiri_plain.py serta retur_masuk/write/plain.py.
- Scope server: backend/src/business/models/{first_incoming,first_jasa,first_bebas_two,simpan_sekali,simpan_kedua,partai_create,transfer_manual,return_incoming,return_outgoing}.rs; gate tidak disimpulkan hanya dari nama UI.

## Curah, kompatibilitas dan integrasi di luar denominator

Karung/curah mengikuti snapshot aturan dan bentuk yang ditawarkan keluarga tersebut. Hasil samping reguler karung/curah telah dibuktikan paket terdahulu; paket Retur ini mempertahankan potongan tara kemasan/lain nol sesuai Native dan bacaan kosong fisik. Tidak menambah mode curah baru atau mengganti hasil ukur. Partai mempertahankan baris berat dan aturan karung existing; multi-input adalah varian satu kontrak, bukan alur tambahan untuk menaikkan angka progres.

Native aktif tetap diperlukan untuk UUID yang hilang/nonkanonis, klien lama, pihak belum tersimpan, pilihan di luar guard/master, backdating khusus dan fallback sebelum RPC. Koreksi, pembatalan, pemeriksaan, sesi/otorisasi, validasi/perhitungan kanonis serta perangkat bukan dianggap sudah diganti hanya karena writer standar Rust. Simpan sementara yang tidak membawa berat baru bisa mempertahankan tiket, bukan writer baru.

Pengiriman bersiklus, pengiriman tertaut, Retur tertaut, Transfer PK, Partai KELUAR dan koreksi lintas aplikasi dicatat sebagai kelompok integrasi terpisah yang belum dinilai lengkap Rust ujung-ke-ujung. Route komoditas KELUAR biasa mengarah ke PENGIRIMAN; itu bukan banyak alur mandiri yang boleh dihitung selesai. Kontrak PadiFlow, sumber bobot normatif, hasil fisik TeraFlow, aturan tiket serta stok/receipt tidak diubah paket ini.

Status keseluruhan yang jujur: 18/20 pada katalog standar mandiri setelah paket ini, ditambah kelompok integrasi/legacy/aksi administratif yang masih harus diaudit sebelum dapat menjadi denominator lengkap seluruh produk. Jangan menampilkan 90% sebagai progres global tanpa menyebut batas katalog.
