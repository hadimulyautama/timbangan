# ADR-001: Antrean Partai kecil — React mandiri dan Laravel Rust

**Status:** Accepted for isolated implementation; release gates pending
**Date:** 8 Desember 2026 (Asia/Jakarta)
**Deciders:** pemilik produk melalui arahan standar HMU; implementer chat PadiFlow/TeraFlow

## Context
Baseline TeraFlow #35 fb29982, Railway d5678826 SUCCESS. `/timbangan/tiket` memakai daftar server 40 tetap; Partai dapat mempunyai konteks pengiriman, snapshot dan nama master dinamis. Detail `/partai/{id}` adalah formulir penulis yang harus dipertahankan. Pool lama Rust SQLx terpisah dari fasilitas database Laravel; menambah pool untuk fitur baru akan meningkatkan batas koneksi.

## Decision
Satu irisan: `/timbangan/tiket?tab=partai` menjadi aplikasi React/TypeScript mandiri. Frontend Vite mempunyai source, npm lock, build dan tes sendiri. REST JSON berversi pada `/timbangan/api/v1/antrean/partai`; kontrak OpenAPI3.1 menghasilkan tipe TS. Cookie/hak produk/tenant kanonis tetap disahkan gateway Native selama transisi; private router Laravel memvalidasi bukti terikat actor/company/room dan use case membatasi operasi baca. Tidak ada frontend akses DB.

Backend fitur dipisahkan fisik menjadi presentation/endpoints + controllers, business/use_cases + services (tipe bisnis dan kontrak repository), persistence/repositories + dao. Native compatibility gateway juga dipisah menurut batas yang sama. Controller tidak menyusun SQL. DAO memakai Query Builder/transaksi Laravel. Seluruh reader Rust lama dan baru memakai satu pool Laravel max2/worker melalui adapter native_pool; kontrak lama tidak berubah dan diuji ulang.

Pembaca Rust dipakai untuk Partai terbuka aktif tanpa pencarian atau konteks integrasi yang belum dimigrasikan. Pencarian, pengiriman/snapshot/lintasan yang memerlukan pembaca kanonis, source drift, timeout, atau reader mati memakai fallback Native utuh dengan bentuk JSON yang sama. Tidak menyaring tiket agar tampak didukung dan tidak menyalin SQL PadiFlow ke DAO Rust baru. Nama jenis memakai katalog kanonis backend. Header reader melaporkan sumber aktual; jangan klaim seluruh Antrean atau frontend lain selesai.

Ukuran halaman 10/20/50/100, bawaan20. Truk tetap layar lama. Total tab dan hasil terfilter dibedakan. HP hanya meminta batch berikut saat digulir; desktop halaman. URL/Back/refresh/posisi dan retry tidak menggandakan kartu. Respons lama/sesi lama diabaikan; data tiket tidak disimpan ke storage luring. JSON masa proses menyajikan bobot tersimpan sebagai teks desimal, bukan hitung ulang. Tampilan kg dua desimal; data/satuan timbangan tidak diubah.

Detail dan semua POST tetap Native. Tautan detail membawa tujuan Kembali yang disanitasi; draf/validasi/idempotensi lama tetap. Tidak ada schema, konfigurasi produksi, perangkat, atau layanan Railway baru. Build Docker menggabungkan dua artefak yang dibangun dan diuji mandiri pada target existing.

## Options considered
- Seluruh Antrean: cakupan nama/pengiriman lintas pemilik memerlukan kontrak batch baru; risiko/ketergantungan lebih besar. Ditunda.
- React di dalam template + business/SQL di controller: lebih singkat tetapi tidak memenuhi standar frontend mandiri/tiga lapisan. Ditolak.
- Partai dengan fallback penuh: cakupan terbatas, kompatibilitas jelas, satu pool. Dipilih; gateway identitas Native dan fallback tetap utang migrasi yang dicatat.

## Consequences and gates
Pemisahan bertahap memberi satu contoh modul utuh tanpa memindahkan penulis. Fallback berarti sebagian permintaan tetap Native, dan kesetaraan datanya wajib diuji. Adapter pool memerlukan regresi Riwayat/Acuan/Master. Jangan memaksakan rollout bila batas akses, snapshot, cleanup atau rollback gagal.

1. Baseline HTTP/SQL sintetis kecil; angka SQLite tidak disebut PG/p95 produksi.
2. OpenAPI dan mock frontend; uji controller, use case dengan repo pengganti, DAO PG.
3. Paritas dua perusahaan/tiga peran, data berubah/expiry/revokasi/fallback dan rollback.
4. Chromium/WebKit HP/desktop, Back/refresh/offline/pulih, kontrak tipe dan aset.
5. Benchmark PostgreSQL/HTTP berpasangan representatif, CPU/RAM/koneksi/SQL terpisah; tidak ada klaim speedup wajib.
6. QA exact, push branch resmi, required checks, izin PR publik khusus bila diminta, merge PR resmi, Railway SUCCESS dan smoke exact.
7. Dampak Website enam permukaan ID/EN dicatat; tidak ada publikasi/penugasan otomatis.
