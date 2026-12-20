# Sistem & operasional — presentasi React baca-saja

Basis #115 `49f5e3bf4e12ecd0232c7652626a01157484c426`. Route operator tetap
`/timbangan/pengaturan?bagian=sistem`; shell memakai guard katalog existing,
`TERAFLOW_REACT_PENGATURAN=1` dan bundle tersedia. `mode=native`, pesan ok/err,
flag mati atau bundle tidak tersedia mempertahankan render Native. Tidak ada
perubahan konfigurasi live dalam kandidat.

GET `/timbangan/api/v1/pengaturan/sistem` memakai `butuh_akun`, DB dan pembaca
identitas/masking Native yang sama. Tidak menerima selector query. Scope yang
berubah ditolak, dan sesi/peran diperiksa ulang setelah pembacaan. Panel sesi
serta informasi skema Admin tidak dikirim untuk Petugas. Status kunci sesi
hanya "sudah diset" atau belum diset, tidak pernah nilainya. Nilai dari pembaca
dibatasi pada field kontrak. Identitas gagal dibaca tidak diganti identitas
perusahaan lain: respons 503 tanpa proyeksi parsial.

Tidak menambah penulis, role atau credential. Tiga klasifikasi error API
existing hanya ditambah path GET ini agar 401/403/503 tetap JSON no-store.
Tautan Operasional memakai route lama beserta kewenangan lama; tidak ada form,
POST perangkat/setelan, sinkron Kledo atau callback dalam halaman React ini.

Katalog ↔ Sistem dapat memakai shell persisten hanya sesudah keputusan HTML
server, scope dan bundle cocok. Kategori form lain tetap pemuatan Native.
Klien lama tetap dapat membuka Sistem melalui navigasi dokumen existing;
klien baru pada server lama mendapatkan Native dari probe atau tautan fallback.
Rollback tidak memerlukan migrasi skema, pembalikan data atau penulis cadangan.

Uji delta lokal: komponen/decoder/router/shell jsdom, proyeksi masking Python,
HTTP aplikasi asli dengan SQLite in-memory, tipe dan build frontend. Browser
390/1280 disiapkan di `test_pengaturan_sistem_browser.py` untuk runner resmi;
file itu bukan bukti eksekusi browser. Pengujian HTTP/SQLite bukan bukti RLS
PostgreSQL produksi atau iPhone fisik. Jangan rilis dari bukti DOM saja.
Protokol lintas aplikasi baru tetap OFF dan tidak masuk paket ini.
