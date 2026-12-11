# Kandidat rilis Native kontrol Riwayat

Base main/live diverifikasi11 Desember2026: v140
`6c91d99f967e6ad4b612a8fcb3dbd609ac3d10c2`. Snapshot platform read-only
menunjukkan deployment SUCCESS dan tidak ada staged change; build itu dapat di-rollback/redeploy.
Tidak ada aksi platform atau data produksi yang diubah.

Delta runtime: guard CSS hidden, pemasangan ulang kontrol setelah pembaruan DOM Native, dan VERSI140→141 untuk
memperbarui URL cache aset. Backend Rust, seluruh frontend React, kontrak,
writer/izin, migrasi, paket bersama, requirements, Dockerfile dan entrypoint
identik v140. Shell/tema/tab lain tidak ikut berubah. Ini bukan rilis migrasi
React/gateway atau Retur Masuk.

12 profil WebKit sintetis dari markup/stylesheet/JS Native lulus:320/1440,
normal/tanpa JS/tanpa dialog, filter default/aktif. Source CSS kandidat sama byte dengan yang diuji; template dan CSS lain sama byte dengan v140. JS Native kini hanya menambah pemasangan ulang kontrol yang idempoten; bagian pagination tidak berubah. Satu kontrol Filter dan Panduan tetap dapat dipakai, isi/form/filter
terpelihara. Tidak ada transaksi atau DB dalam reproduksi tersebut.

Profil `uji.yml` yang sudah ada ditambah pilihan **riwayat-kontrol**; workflow_dispatch atau push pada tepat satu branch kandidat kontrol.
Push main, branch lain, dan PR tidak ditambahkan sebagai trigger. Semua job
lama tetap mensyaratkan input cakupan masing-masing; pada push branch ini
hanya riwayat-kontrol yang berjalan. Ini bukan CI penuh atau pemicu deploy.
Profil ini memakai build image/source-rebuild v140 dan kandidat tanpa
publikasi image, serta bootstrap fixture dua aplikasi yang sudah ada. Mode
baru berhenti setelah seed dan latihan image; tidak mengulang suite Rekap,
benchmark, frontend/domain atau penulis terdahulu. Fixture tetap dihapus oleh
controller existing. Image berurutan v140→kandidat→v140 pada company41;
12 profil browser aktual kandidat, guard401 dan fingerprint tabel bisnis.
Company42 tidak mengulang image karena delta CSS tidak mengubah kebijakan;
bukti dua perusahaan existing hanya dipakai untuk source yang identik.

**Gerbang image/CI pertama telah dijalankan; build lulus, browser belum lulus sehingga belum boleh rilis.** Docker/podman tidak
tersedia di host cloud saat ini. Rehearsal adalah image hasil rebuild source,
bukan digest image produksi historis. Rollback Railway resmi dipertahankan
terpisah. PR42 yang khusus telah dibuka setelah izin publikasi. Kandidat belum boleh dipromosikan sampai gerbang final lulus. Tidak ada klaim live sebelum SUCCESS exact,
health/asset dan penolakan tanpa login diverifikasi setelah rilis.

Tindakan berikut: perbarui hanya PR42 dengan delta kontrol terverifikasi, verifikasi hanya gerbang riwayat-kontrol terpicu (jangan dispatch ulang
bila sudah berjalan), perbaiki delta bila gagal,
verifikasi review/checks/main belum berubah, promosi normal, observasi Railway
SUCCESS dan smoke GET read-only. Jangan memakai profil default semua atau
skip-ci/bypass. Jika base berubah, review delta dahulu.

## Delta gerbang image

Build baseline dan kandidat pertama lulus. Browser image menemukan keadaan kontrol berubah saat pembaruan Native; reproduksi ringan dengan kode morph/SSE Native menunjukkan Panduan kembali ke fallback. Kontrol kini dipasang ulang secara idempoten setelah teraflow:data/pageshow dengan listener lama dilepas. Guard CSS dan fallback tanpa JS/dialog tetap. Uji delta memeriksa dua morph berturut-turut dan klik/keyboard; gerbang image diulang pada head final, bukan menganggap run pertama lulus. Tidak ada perubahan transaksi, role, React/Rust atau skema.

Gerbang kedua mencapai dan meluluskan kontrol pada profil pertama, lalu berhenti pada POST aktivitas Monitoring Native yang sah setelah input keyboard. Harness final memvalidasi payload terhadap model Batch kanonis, URL same-origin exact, HMAC-shaped cap dan hanya interaksi/layar lainnya; galat_browser, payload asing dan semua POST bisnis tetap gagal. Fingerprint seluruh tabel bisnis tetap wajib identik. Tidak ada perubahan runtime produk pada delta harness ini.

Gerbang ketiga berhenti pada asumsi harness bahwa SSE pertama selalu memicu morph dalam10detik. Kontrak kontrol tidak mengubah waktu SSE. Gerbang final menguji dua GET HTML autentik nyata (same-origin, identitas sama, redirect ditolak) dan fungsi Native KEADAAN_BACA ambil/tukar/pulihkan, lalu event teraflow:data. Ini menguji langsung lifecycle yang diubah tanpa klaim pengukuran delivery SSE. Runtime produk dan sembilan pemeriksaan klasifikasi sebelumnya tetap dipakai ulang.

Gerbang keempat menemukan selector harness cari yang ambigu karena input tersembunyi pagination memakai nama sama; selector dibatasi ke input search di form filter, kondisi nilai tetap sama. Sesudah koreksi, seluruh12profil harness yang sama lulus pada Native sumber lengkap+PG17 sintetis, termasuk dua GET/morph, filter aktif, fallback, metadata ketat dan fingerprint bisnis. Database/server/private runtime dihapus dan diverifikasi. Diagnostik source memakai fallback pembaca Python; ini bukan pengganti gerbang image Linux/Rust yang tetap wajib. Tidak ada delta runtime produk.
