# Jejak audit — presentasi React/TypeScript internal

Basis resmi #117 `96303aa9b29f966172a19b25c0b1c1718627ef7a`.
Alur tetap Pengaturan → Pengguna → Jejak audit, Super Admin saja. Form GET,
filter tanggal/aksi/oleh/cari, ukuran 10/20/50/100 (bawaan20), pagination dan detail sebelum/sesudah
memakai pembaca `audit_ui.reader.bahan` yang sama dengan HTML Native.
Pembaca hanya memakai TimbanganAudit dan TimbanganAkun lokal. Tidak ada
panggilan PadiFlow, penulis audit/tiket/master, RPC Rust atau perubahan RBAC.

GET `/timbangan/api/v1/audit` mengirim teks proyeksi yang sama, bukan model ORM
atau JSON audit mentah. Format angka historis tidak dihitung ulang. Nilai lama
JSON/tidak-JSON, akun terhapus dan penanda perbaikan sistem tetap terlihat.
Tidak menebak company_id/aktor untuk histori; pembatas server-room dan sesi
existing tetap berlaku. Scope yang diharapkan klien dan identitas/peran sesi
diperiksa sebelum dan sesudah baca. Revoke/outage tidak mengirim data parsial.
HTML lama mempertahankan penjaga butuh_super dan pembaca/filter yang sama.
Pagination diterapkan pada LIMIT/OFFSET server dan hitungan seluruh hasil filter;
urutan waktu+ID existing tetap. Ukuran tidak sah kembali20, halaman melampaui
hasil dijepit ke halaman terakhir. Kontrol bawah selalu tersedia, termasuk0data.

Desktop memakai tabel dan navigasi halaman; HP memakai satu kartu per audit,
pemuatan berikutnya baru setelah niat gulir pengguna dekat bawah atau Muat lagi.
Gagal append mempertahankan kartu dan Coba lagi pada halaman yang sama.
Perubahan scope/total/filter/versi atau ID berulang menolak append dan menghapus
baris dari tampilan sampai sesi/daftar diperiksa. Tidak menjanjikan snapshot
lintas request. API hanya mengirim maksimum100baris per request, bukan semua
arsip untuk dipotong di browser. COUNT dan daftar opsi tetap pembaca existing.

URL membawa filter/ukuran/halaman, serta penunjuk baris saat muat kartu lanjutan.
Back/Forward/refresh memulihkan halaman tersebut. Pilihan ukuran disimpan saja
pada namespace opaque scope server (aktor, role, cookie sesi, ruang/company),
tidak pernah isi audit; sesi/tenant berbeda tidak meminjam preferensi. URL sah
didahulukan. Scope awal di HTML sah menghindari baca halaman20 sebelum memilih
preferensi. Perubahan filter/ukuran memakai Router/JSON pada shell yang sama;
input filter yang belum diterapkan tidak ditimpa respons terlambat.

API menggunakan adapter pembaca Native existing untuk tabel audit/akun;
aturan batas ukuran murni di business/paging.py, tanpa ORM/HTTP. Ini migrasi
presentasi React, bukan klaim pembaca audit sudah Rust. Tidak ada perubahan
pada service/writer/DAO lama atau kepemilikan tabel.

Flag `TERAFLOW_REACT_AUDIT` mengikuti `TERAFLOW_REACT_PENGATURAN` bila belum
diset; keduanya default tidak aktif. Audit dapat dimatikan sendiri dengan 0.
`mode=native`, pesan ok/err, flag mati atau bundle hilang memakai HTML lama.
No-JS mempunyai tautan Native dengan filter/ukuran yang sama dan kontrol GET bawah. Navigasi masuk/keluar layar Audit tetap
memakai navigasi dokumen seperti semula; tidak menambahkan audit ke lifetime
shell persisten yang dapat melewati keputusan HTML server.

Rollback cukup image kompatibel/flag Audit OFF: tidak ada migrasi skema,
credential atau pemindahan data. Header health `X-TeraFlow-Audit-UI` hanya
readiness nonrahasia. Native fallback bukan fallback penulis karena paket ini
tidak melakukan operasi tulis sama sekali. Tidak mengaktifkan protokol baru.

Gate delta: decoder/component TS, aplikasi HTTP in-memory (fixture existing),
regresi Native yang terdampak, batas0/di bawah/tepat/di atas ukuran, SQL LIMIT100,
respons lama/retry/append aman, typecheck/build serta browser390/1280 dari
entry point lama, pagination/history, outage dan no-JS. Berkas tes browser
bukan bukti eksekusi. Catat engine/perangkat sebenarnya; jangan menyebut DOM
atau HTTP sintetis sebagai bukti browser, PostgreSQL RLS, atau iPhone fisik.

Acuan daftar: ATURAN-DAFTAR HMU4Des2026, SHA256
`b87dc005a312c08316b3f4850a80a0e4486ece9162efaa2d7cd4bcbf7c415a2c`.
Bukti68cc351 dipakai sebagai paritas Native awal, bukan bukti standar daftar
atau browser paket baru. Standar baru memerlukan dua sesi delta aset baru.
Tidak ada PostgreSQL/RLS/alat fisik atau iPhone nyata yang diklaim dari fixture
memori. Jalur kueri SQL serta kebijakan akses existing dipertahankan.
