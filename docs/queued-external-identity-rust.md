# Rust untuk identitas hasil samping melalui antrean

Paket ini melengkapi alur Barang Masuk reguler hasil samping berantrean yang sudah memakai Rust pada Simpan sementara dan Selesai. Perubahan penulis hanya pada gerbang identitas timbang pertama existing: kendaraan/sopir baru, normalisasi nama tersimpan, dan alias yang sudah terkonfirmasi. Bukan writer kedua atau perubahan format antrean.

## Cakupan dan capability

Supplier tersimpan,MASUK/DUA_KALI nonjasa,UUID intent kanonis,tidak bertaut: MENIR_MASUK,BEKATUL_MASUK,REJECT_MASUK dan HS_<15 HEX>_MASUK dari katalog aktif. Karung/curah tetap dari snapshot awal.

TERAFLOW_RUST_QUEUED_EXTERNAL_IDENTITY default1 dan capability first_external_queued_identity_v1 mengizinkan allow_external pada resolver/vehicle policy existing untuk antrean. Gateway membentuk queued_external_identity=true hanya bila plan queued external memerlukan descriptor identitas/new vehicle. Marker plain/plain_external tidak diterima bersama mode baru. Antrean master tersimpan dan plain99 tetap kontrak semula,bahkan ketika flag baru0.

Backend memeriksa flag mode baru serta flag driver/vehicle existing. Alias memakai snapshot target terkonfirmasi dan lock tabel existing;tidak menulis alias baru,tidak memilih identitas fuzzy. Dua niat sah dapat berbagi satu master dan tetap dua tiket/nomor. Health X-TeraFlow-Queued-External-Identity-Writer menyebut laravel-rust-ready bila capability,flag dan kebijakan identitas siap.

## Receipt dan transaksi

Receipt actor/route/payload/capture timestamp tetap tabel/format existing. Nomor,master,tiket,muatan,audit,proses dan jawaban commit atomik. Retry/paralel niat sama satu tiket/audit aksi;niat berbeda tetap berbeda. Receipt pending yang muncul setelah preflight tidak dianggap reservasi sendiri untuk mode baru;server menahan503 tanpa menulis.

Sesi/akun/key/timestamp/domain/supplier tetap divalidasi backend. Perubahan target alias,supplier atau entitlement setelah persiapan ditolak tanpa partial write. Invalid input dapat dikoreksi dengan key yang sama sebelum commit. ACK hilang tidak memanggil Native sesudah RPC;UI tetap memakai antrean lokal dan tombol sinkronisasi existing.

Tidak mengubah luring.js,React/form,alat,pembulatan,hasil fisik/tara,perhitungan,skema,stok/order/receipt PadiFlow,Pengiriman/Retur tertaut/TransferPK atau aturan tiket bersama. First tanpa UUID tetap Native legacy;UUID antrean tidak sah tetap ditolak.

## Versi lama,pembatalan dan rollback

Source99 dan binary99 membaca receipt JSON baru sebelum resolver identitas. Flag/capability belum siap atau sidecar99 memilih Native99 sebelum RPC,yang tetap dapat membuat receipt untuk identitas baru. Source100 dapat membaca hasil Native99 itu. Tidak diperlukan rilis kompatibilitas baru karena receipt antrean sudah ada.

Rollback mempertahankan skema0052/data dan memakai flag baru0 atau source/image99. Tidak ada fallback setelah hasil kirim ambigu. Tab99 Native/React yang mengantrekan saat offline tetap mengirim setelah server update dengan origin,dokumen,key,payload dan capture timestamp semula.

Pembatalan tetap route/layanan Native existing:petugas mengikuti batas existing pada tiket terbuka,Admin pada tiket selesai. VOID tidak menghapus hasil ukur/riwayat. Retry receipt setelah VOID hanya membaca hasil lama,tidak membuat tiket/menghidupkan tiket kembali atau menambah audit. Aksi baru lain tetap mengikuti guard lama.

## Bukti delta

scripts/rust_save/external_queue_identity_entry.py pada runner PostgreSQL disposable existing memeriksa lima kode×karung/curah,identitas baru/alias/normalisasi,Native99 parity sampai selesai,retry/paralel/master bersama,ACK,rollback atomik,capability/flag/tenant/pending/stale/header/domain,VOID dan receipt99. Health diuji dengan flag/capability identitas hidup/mati.

Browser klik Native/React390/1280 dari first,Tiket Aktif,sementara,Selesai hingga Detail/Riwayat,serta pembatalan melalui Tindakan lainnya. Pemulihan ACK memakai Coba sinkronkan/Buka hasil;dua tab exact99 dibuat offline sebelum update. Uji fungsional headless mengikuti reduced-motion existing;tidak mengklaim uji animasi Safari/iPhone fisik.

Bukti identik99 untuk tahap lanjutan,plain/form/device dan perhitungan dipakai ulang. Hanya fixture sintetis milik tes dengan cleanup;tanpa CI penuh,data uji Beta/produksi,biaya/akses baru atau perubahan kontrak tertaut. Jalur Native/fallback yang masih dibutuhkan dipertahankan.
