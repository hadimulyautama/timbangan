# ADR-005 — Detail Pengiriman selesai, satu paket baca

Baseline TeraFlow v138 / #39 `d2f661f600d91bf825377c00352a312610ba3d22`.
Provider PadiFlow `9bb80663a35eee52c4a1d5be97582e08d5edd2b0` sudah memiliki
GET `/internal/pengiriman/v1/tiket/{id}/status`. Kandidat v139 belum tayang.

Satu paket ini mencakup konsumen status, layar React/TypeScript, pembaca
Laravel for Rust resmi 0.2.0 dan QA/pemulihan/rilis. Frontend ada di
`frontend/src`, kontrak OpenAPI 3.1 di `contracts/openapi`, backend Rust pada
`backend/src/presentation/{endpoints,controllers}` →
`business/use_cases` → `persistence/{repositories,dao}`. Memakai proses dan
pool Rust existing (maksimal dua koneksi), tanpa layanan/database baru.
Native tetap menjadi pemilik autentikasi, kebijakan tindakan, pemeriksaan
kompatibilitas snapshot dan semua penulis. Migrasi ini bukan penggantian
seluruh backend menjadi Rust.

## Batas baca dan identitas

REST `/timbangan/api/v1/detail-pengiriman` mendukung hanya tiket KELUAR,
DUA_KALI, SELESAI, AKTIF dengan snapshot muatan yang sah, tanpa PK, transfer
atau lembar Pemeriksaan. Ketidaksiapan reader, perubahan source domain,
record yang belum didukung atau snapshot rusak memilih seluruh halaman
Native. Tidak menyusun form atau transaksi sebagian. API Detail v1–v3
tetap sama. Frontend mencoba API baru hanya setelah v3 mengembalikan Native;
backend lama yang belum memiliki route tetap mengembalikan seluruh halaman
Native. 401/403/404 tiket nyata tidak boleh dianggap fallback kompatibilitas.

Bukti privat Rust menandatangani path khusus, id, aktor, peran, perusahaan,
ruang dan kedaluwarsa. SQL lokal menggunakan snapshot REPEATABLE READ,
READ ONLY serta pemeriksaan ruang dalam transaksi yang sama; tidak membaca
tabel PadiFlow. Status dibaca melalui API pemilik setelah sesi repository dan
metadata lokal ditutup. Kedua pembacaan bukan satu snapshot lintas aplikasi:
status memiliki `checked_at`; hasil timbang tetap berasal dari catatan lokal.

Header pemilik menggunakan `produksi_akun.id` dan versi dari cookie sesi
bersama yang telah ditandatangani/divalidasi, bukan id/versi profil lokal.
Sesi legacy yang tidak terikat tidak memperoleh kredensial buatan; halaman
Native dipertahankan. Setting API/token existing dipakai tanpa konfigurasi
produksi baru. GET pemilik dibatasi deadline total dua detik dan 1 MiB, tanpa redirect,
proxy lingkungan atau retry otomatis. Tidak ada cache status lintas sesi. Uji respons yang menetes sedikit demi sedikit
membuktikan deadline total, bukan hanya timeout tiap potongan jaringan.

401/403 pemilik menghasilkan `forbidden`; timeout/gagal/kontrak rusak
menghasilkan `unavailable`; status `tidak_pasti` tetap berbeda dari `belum`.
Tidak kembali ke pembacaan langsung database PadiFlow ketika izin ditolak.
Tidak menurunkan kegagalan menjadi nol atau belum diverifikasi.

## Penyajian dan penulis tunggal

Berat barang truk merupakan hasil timbang tersimpan setelah tara. Acuan
pelanggan adalah snapshot muatan, bukan hasil timbang tiap pelanggan.
Kelompok dibedakan dengan ID dan nama, dengan urutan sumber dan Decimal
utuh; tidak dibagi ulang di frontend. Nilai kg ditampilkan dua desimal.
Tara per baris dihitung NUMERIC di pembaca dan diverifikasi dengan kontrak
Native, tidak memotong tara lain dua kali. Harga/HPP dan snapshot mentah
tidak diteruskan. Field opsional catatan lama tetap wajib sesuai tipe DTO publik;
objek pada nama atau boolean pada ID memilih fallback Native, bukan diteruskan
ke React atau ditebak menjadi identitas sah. Jejak perangkat, petugas dan cetak berasal dari data lama.

React menyediakan panel Muatan, Perhitungan, Jejak, serta Perbarui status /
Coba lagi. Kembali meneruskan filter dan jangkar tiket yang sah. Panel tetap
terbuka ketika status dibaca ulang; perubahan/revokasi sesi mengosongkan data
operasional sebelum membaca ulang. Tautan Koreksi, Cetak dan tindakan lain
kembali ke handler Native. Tidak ada Simpan/POST bisnis pada layar baca ini.
Tiket terbuka, batal, PK, transfer dan pemeriksaan tetap di layar lama. Catatan
muat lama tanpa ID kiriman diberi label demikian, tanpa menampilkan nomor
kosong atau mengarang ID. Harness fixture tidak disertakan dalam image aplikasi.

## Bukti lokal dan batas

- 56 tes konsumen/identitas/codec/versi/health dan 41 regresi Detail serta
  pengiriman Native lulus, 0 skip; 28 tes frontend lulus, tipe/build lulus.
- Rust library existing 6 tes lulus; binary native untuk fixture terbangun.
- Entry point autentikasi nyata → Rust TF → HTTP pemilik → auth/PG/Rust PF
  lulus pada dua perusahaan dan tiga peran, termasuk 404 tiket asing,
  401 sesi asing/versi dicabut, 409 scope lama, izin pemilik dicabut,
  status tidak pasti, HTTP timeout nyata dan retry.
- Pada skema hasil migrasi resmi kedua aplikasi: fallback lima kelas record,
  snapshot rusak, pelanggan bernama sama dengan ID berbeda, feature-off,
  enam pembaca bersamaan, pool <=2, lock timeout sekitar 2 detik dan restart
  reader lulus. Sidik tabel bisnis/audit/izin/pengaturan/skema sebelum/sesudah tetap; semua DB fixture dihapus.
- 36 profil browser: Chromium macOS dan WebKit Linux ARM64, masing-masing
  320/390/1440 x 3 peran x 2 perusahaan, lulus. WebKit macOS gagal bahkan
  pada about:blank; tidak diklaim lulus Safari fisik. Ini bukan bukti image
  produksi Linux amd64 atau sesi GUI produksi.

Pengukuran diagnostik kecil, satu tiket/dua pelanggan/empat baris, n=100 per
varian, satu pembaca, urutan ABBA dua kali dengan 25 sampel per blok:

| Jalur | p50 ms | p95 ms | p99 ms | ORM gateway | Semua statement PG, trace terpisah |
|---|---:|---:|---:|---:|---:|
| Native HTML | 15,44 | 18,53 | 19,80 | 29 | 32 |
| Probe v3 + JSON Pengiriman/status | 42,47 | 49,48 | 57,50 | 22 | 74 |

Payload berbeda: HTML 28.538 byte vs dua JSON 4.782 byte; aset React dan
render browser tidak termasuk. Statement PG termasuk batas transaksi dan
pembacaan provider; berkurangnya ORM gateway bukan pengurangan total SQL.
Trace TF Rust 10 statement (probe + pembaca baru), PF Rust 6; sisanya
Native/auth/transaksi. Logging diagnostik aktif pada kedua varian. p99 dari
100 sampel hanya deskriptif, bukan SLO. Tidak mengklaim percepatan, kapasitas
arsip besar, CPU/I/O/lock produksi atau penghematan RAM. Penulis tidak diubah.

## Gerbang dan pemulihan

Profil manual `uji.yml`, `cakupan=detail-pengiriman-baca` hanya menjalankan
paket ini. Tidak memicu profil `semua`. Profil menyiapkan PostgreSQL 18.6
terisolasi, image Linux amd64 source baseline dan kandidat tanpa publikasi,
reader pemilik pada pin di atas, frontend, migrasi bersama, browser dan lima
siklus image: baseline → kandidat → baseline, kandidat fitur nonaktif, dan
kandidat Rust nonaktif. `run.py` menolak admin DB non-loopback/non-uji,
membuat nama DB UUID, membatasi proses dan membersihkan DB miliknya.
Akses production/secret tidak diperlukan.

Belum dijalankan: gerbang Linux amd64/image dan readback runtime produksi.
Source rebuild rollback berbeda dari digest image produksi historis.
Railway baseline #39 masih SUCCESS dan dapat di-rollback menurut readback
metadata; jangan menandai gate kandidat lulus dari bukti itu.

Rollback aplikasi: `TERAFLOW_REACT_DETAIL_PENGIRIMAN=0` memilih halaman Native
untuk irisan ini; kegagalan child Rust juga memilih Native. Konfigurasi tidak
perlu diubah untuk menguji fixture. Rollback resmi ke deployment #39
mempertahankan schema dan seluruh writer. Kandidat tidak membawa migrasi.
Uji image wajib sebelum promosi; jangan membypass gate. Izin satu PR publik
#39 telah digunakan dan tidak mengizinkan push/PR baru paket ini.

## Dampak Website

Panduan ID/EN: penjelasan berat truk vs acuan pelanggan, dua status terpisah,
retry dan jalur Native. Pembaruan ID/EN: cakupan baca selesai saja setelah
SUCCESS. Contoh ID/EN: gunakan data sintetis, termasuk timeout dan nama sama.
Enam pemeriksaan tersebut masih menunggu owner Website; tidak ada perubahan,
penugasan atau publikasi Website dari kandidat ini.

Catatan oracle image: startup aplikasi normal menulis heartbeat
`hmu_monitoring_sources`; satu GET anonim yang sengaja diuji menghasilkan
satu event `respons_web/401/GET` pada `hmu_usage_events`. Fixture memeriksa
tepat satu sumber company41/TeraFlow dan tepat satu event anonim itu;
tidak mengecualikan perubahan tabel lain. Seluruh sidik transaksi, stok,
audit, akses, pengaturan dan versi skema harus tetap identik. Tidak ada
flag monitoring palsu atau penghentian monitoring produk untuk meluluskan tes.
