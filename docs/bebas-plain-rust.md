# Jasa Timbang Bebas HTML tanpa antrean

Sumber #100 menawarkan SEKALI dan DUA_KALI pada radio formulir timbang1.html serta model FreeWeighPage. Sekali langsung menyimpan dan menutup tiket; tidak dibuat timbang kedua fiktif. Dua Kali menyimpan pertama, dapat Simpan sementara, lalu Selesai. HTML biasa/no-JS tidak diubah menjadi antrean. React dan luring.js tetap byte-identik; React/Native ber-JS tetap memakai antrean existing.

Scope baru: jenis BEBAS built-in dengan aturan MANUAL/TIDAK_ADA/TIDAK_ADA, pelanggan tersimpan, UUID kanonis, tanpa tautan atau pihak free-text. Identitas kendaraan opsional, sopir baru dan alias terkonfirmasi memakai resolver/transaksi existing. Tara manual, angka mentah, status TANPA_KONTROL, audit dan proses internal/pabrik tidak berubah menjadi stok atau receipt PadiFlow.

## Negosiasi dan satu unit

TERAFLOW_RUST_PLAIN_BEBAS default1, TERAFLOW_NATIVE_PLAIN_BEBAS_RECEIPT default1, capability first_bebas_plain_once_v1, first_bebas_plain_two_v1 dan second_bebas_plain_v1. Flag/capability writer serta kebijakan identitas existing tetap diperiksa. Health X-TeraFlow-Plain-Bebas-Writer dan X-TeraFlow-Native-Plain-Bebas-Receipt melaporkan kesiapan terpisah.

Adapter mengirim marker plain_bebas=true dengan queued=false ke unit Sekali/pertama/lanjutan existing. Marker silang transport/keluarga ditolak server. Jawaban HTML adalah redirect existing, bukan JSON antrean. Kesalahan validasi HTML kembali ke formulir; receipt pending/konflik/konfirmasi ambigu memakai halaman pemeriksaan yang mempertahankan key/payload asal. Tidak ada Native fallback setelah dispatch ambigu.

Native juga menyimpan receipt dalam timbangan_kiriman existing melalui _entry(...,bebas=True). Pembungkus terluar menguasai unit; marker internal request.state mencegah pembungkus receipt lain membuat klaim kedua. Marker ini bukan header/isian klien dan dipulihkan pada finally. Fresh auth, constraint key, receipt ownership, snapshot proof serta lock tiket tetap diperiksa. Master, nomor, tiket, audit, proses dan receipt commit utuh atau tidak sama sekali.

Dua intent yang sah tetap dua tiket bernomor berbeda, termasuk bila formulir/discriptor baru disiapkan sebelum salah satunya commit dan berbagi satu master. Retry identik mengembalikan receipt yang sama. Pending receipt yang sudah dimiliki request lain ditahan503, tidak diadopsi.

## Versi lama dan rollback

Receipt committed diperiksa sebelum memulai mutasi. Native kompatibel dengan flag Rust0 atau sidecar mati dapat replay hasil Rust, menulis aksi baru dan menghasilkan receipt yang dapat dibaca kembali oleh Rust. TERAFLOW_NATIVE_PLAIN_BEBAS_RECEIPT=0 adalah replay-only: tetap baca hasil committed, tahan intent baru. Skema0052 tetap, tidak ada migration/drop/backfill.

Lantai rollback penulisan HTML Bebas adalah kode paket ini dalam mode Native kompatibel. Mengembalikan image/source100 untuk melayani penulisan HTML bukan rollback aman setelah receipt baru dipakai: source100 mengabaikan receipt HTML Bebas, terutama sementara. Gunakan flag Rust0 pada image kompatibel sambil mempertahankan skema/data. Tidak mengklaim mixed old100 plain writer aman.

Source100 first yang sudah mempunyai kunci_kiriman dapat diadopsi lewat comparator Native asli tanpa pengukuran/audit baru. UUID historis yang sah tidak diganti. Draf lama tanpa proof yang belum menyimpan berat kedua dapat memulai receipt. Bila berat kedua sudah ada tetapi receipt/proof kiriman lama tidak dapat dibuktikan, tahan503 tanpa retry buta, tanpa receipt palsu atau key/tiket pengganti. Formulir segar dengan proof hanya untuk aksi baru setelah pemeriksaan. Klien tanpa UUID/nonkanonis tetap Native legacy; bukan klaim idempotensi baru untuk klien itu.

Antrean source100 tetap JSON dan transport/capture/key lama. Uji browser mempertahankan dokumen/origin saat antrean offline source100 dikirim setelah server update, dengan replay exact request dan satu Riwayat.

## Bukti dan batas

scripts/rust_save/bebas_plain_entry.py dan bebas_plain_legacy.py hanya memakai database loopback disposable. Parity dua perusahaan, dua mode, sopir/kendaraan/alias, tara manual, nomor/tiket/audit, retry/paralel, ACK Rust dan Native, rollback atomik, flag/backend/pending, role/tenant/stale, Native sidecar mati, compatibility100, regresi receipt reguler serta UI390/1280 dan tab100.

Uji UI headless fungsional mengikuti reduced-motion existing; no-JS membuktikan HTML tanpa antrean, Native/React ber-JS membuktikan antrean lama. Tidak ada uji alat timbangan/printer atau Safari/iPhone fisik dan tidak ada mutasi Beta/produksi. Perangkat, React/aset, kontrak integrasi, stok, sesi/peran dan fallback aktif dipertahankan.
