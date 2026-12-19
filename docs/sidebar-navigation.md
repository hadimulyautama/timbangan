# Sidebar TeraFlow tetap pada tempatnya

Bingkai konten lebar pada CSS lama (`.bingkai.lebar ~ .bawah .bawah__isi`)
menambahkan padding 8px/10px ke daftar menu Riwayat/Laporan. Beranda memakai
padding nol. Teks aktif juga berpindah dari bobot font 400 ke 600. Tautan
anchor biasa memuat ulang dokumen dan membuat ulang menu ketika konteks
halaman belum selesai dibaca.

`PersistentShell` menjaga satu `ShellFrame` di atas router. Halaman hanya
mendaftarkan metadata chrome; children/formulir tidak disalin atau dipindahkan
melalui HTML. Tautan layar baca utama memakai navigasi router setelah GET HTML
resmi membuktikan renderer, flag dan bundle yang sama, lalu GET konteks
memastikan scope sesi serta menu yang diizinkan masih cocok. Tidak ada
permintaan tulis. Respons HTTP 5xx/koneksi gagal mempertahankan halaman lama
untuk dicoba lagi; respons terlambat setelah klik berikutnya dibuang.

Beranda, Tiket Aktif (Truk/Partai), Riwayat, Rekap dan katalog Pengaturan
berbagi shell. Formulir timbang/akun, pemeriksaan/pemantauan Native, mode
Native, unduhan, tautan luar, hash dan klik modifier tetap memakai siklus
hidup browser. Renderer Native, flag mati, bundle baru atau sesi berubah
memakai pemuatan resmi; tidak memaksakan renderer React. Aturan akses dan
penulis transaksi tetap di backend.

CSS TeraFlow memisahkan padding sidebar dari lebar konten, menyamakan bobot
font 500 serta memakai font sistem lokal di sidebar agar unduhan webfont
terlambat tidak memindahkan label. Ikon, label dan badge mempunyai kolom
terpisah. Preferensi lebar diterapkan sebelum stylesheet/paint pertama pada
Native dan React. Posisi scroll disimpan per entri history di memori saja;
Back menunggu konten siap lalu mengembalikan posisi baca.

UI versi 143 menyertakan CSS pada precache existing. Tidak mengubah IndexedDB,
draf, kiriman, kunci intent, perangkat, perhitungan, schema atau kontrak
PadiFlow. Flag `TERAFLOW_SHELL_NAVIGATION=0` mematikan perpindahan client pada
pemuatan dokumen berikutnya dan target GET berikutnya. Dokumen/bundle lama
memakai navigasi normal. Rollback #87 mempertahankan skema serta antrean;
tidak perlu menghapus storage atau memasang ulang aplikasi.

Uji delta: unit DOM mempertahankan identitas sidebar/input/key dan membersihkan
identitas saat sesi ditolak; browser Chromium aktual memakai bundle serta
model baca sintetis pada loopback, mengukur koordinat/font setiap frame pada
390/1280, tema terang/gelap, lebar 226/300, dua perusahaan dan role berbeda.
Tambahan: geometri template Native, Back/Forward dan kartu Riwayat terakhir,
network/HTTP 503, balapan klik, scope berubah, flag/renderer/bundle fallback,
serta tab Truk–Partai. Tidak memakai database atau transaksi hidup. Fixture
Native hanya menguji template/CSS/resize/drawer; pemilik perangkat/antrean yang
byte-identik tidak diinisialisasi. Ini bukan uji iPhone atau alat fisik.

Jalankan setelah build lokal dan dependensi yang sudah tersedia:

```sh
npm --prefix frontend run build
node scripts/ui_navigation/fixtures.cjs > /tmp/teraflow-ui-models.json
python scripts/ui_navigation/browser.py --models /tmp/teraflow-ui-models.json --out /tmp/teraflow-ui-proof --chromium /path/to/chromium
python scripts/ui_navigation/gates.py --models /tmp/teraflow-ui-models.json --out /tmp/teraflow-ui-gates --chromium /path/to/chromium
python scripts/ui_navigation/extra.py --models /tmp/teraflow-ui-models.json --out /tmp/teraflow-ui-extra --chromium /path/to/chromium
```

Router dapat menampilkan Beranda sebagai `/timbangan` tanpa garis miring akhir.
Guard client menyamakan tepat alias itu dengan `/timbangan/` agar klik sesudah
Beranda tetap berada pada shell yang sama. Tidak menormalisasi key/intent,
endpoint tulis atau path lain. Uji loop mencakup Tiket → Beranda → Tiket,
kemudian Back ke Beranda dan membuka Riwayat.
