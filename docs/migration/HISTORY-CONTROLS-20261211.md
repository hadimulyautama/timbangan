# Kontrol Filter dan Panduan Riwayat

Pemilik TeraFlow. Reproduksi sintetis memakai potongan template daftar Native,
macro Panduan, enam CSS serta JavaScript Native yang sebenarnya; bukan sesi
produksi atau bukti seluruh halaman Riwayat/migrasi React.

Sebelum patch, WebKit320/1440 menunjukkan dua pembuka Filter dan dua Panduan
ketika JavaScript tidak berjalan. Ketika showModal tidak tersedia, Panduan
juga dua. Kondisi JavaScript normal mempunyai satu masing-masing. Shell base
Native tidak menyediakan Panduan atau Filter global tambahan pada source ini;
hasil tersebut tidak membuktikan penyebab semua pengamatan produksi.

Penyebab fixture: display:inline-flex pada .tbl mengalahkan display:none dari
UA untuk elemen beratribut hidden. Patch hanya menambahkan guard scoped untuk
[data-rh-filter], [data-rh-guide] dan [data-rh-guide-fallback] ketika hidden.
Summary filter sudah mempunyai guard sebelumnya. Fallback tetap fungsional;
tidak menghapus Cari, form GET, Terapkan filter atau isi Panduan.

Sesudah patch: enam profil default dan enam profil dengan filter aktif lulus
pada320/1440 (normal, tanpa JS, tanpa dialog). Satu pembuka setiap fungsi;
keyboard, tanggal/pilihan/search yang tetap, form GET, dialog/Escape/fokus balik
serta isi fallback diperiksa. Selector tes select bersarang sempat diperbaiki;
produk/form/akses tidak diubah untuk membuat tes lulus. Tidak ada DB, data
produksi, perangkat atau Simpan. Semua HTTP server/browser milik uji ditutup.

Repro: `python tests/qa/history_controls.py <direktori-baru> --expect-single`,
serta `--active-filter` untuk kasus aktif. Dependensi yang sudah dipakai:
Python3.12, Jinja2 dari venv terkunci, Playwright1.62/WebKit resmi. Bukti asal:
HISTORY-CONTROLS-TEMPLATE-BEFORE, HISTORY-CONTROLS-AFTER,
HISTORY-CONTROLS-ACTIVE-SELECTOR dan RESULTS/MANIFEST/screenshots pada checkpoint
privat. Tidak mengklaim Chromium, Safari fisik, nonaktifnya seluruh JS browser
produksi, atau semua kombinasi pencarian backend.

Perbaikan ini dapat dipisahkan di atas v140 tanpa membawa gateway, React,
provider atau migrasi. Cache perlu version bump tersendiri pada kandidat rilis
Native. Build/startup/rollback image kandidat dan prosedur PR/CI/Railway tetap
harus lulus sebelum rilis.

## Delta gerbang image

Build baseline dan kandidat pertama lulus. Browser image menemukan keadaan kontrol berubah saat pembaruan Native; reproduksi ringan dengan kode morph/SSE Native menunjukkan Panduan kembali ke fallback. Kontrol kini dipasang ulang secara idempoten setelah teraflow:data/pageshow dengan listener lama dilepas. Guard CSS dan fallback tanpa JS/dialog tetap. Uji delta memeriksa dua morph berturut-turut dan klik/keyboard; gerbang image diulang pada head final, bukan menganggap run pertama lulus. Tidak ada perubahan transaksi, role, React/Rust atau skema.
