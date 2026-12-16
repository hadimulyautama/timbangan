# Kontrak pasangan siklus — kandidat privat TeraFlow

Base TeraFlow #61 `ea5b46e7f1a6a500a4764f8543d3ca11c8ef2491`, peer exact PadiFlow `d17f978fa27c6b772d104c74f25487b521804909` di atas authority `562405941035efbd138be270481ac53abb0163d9`. Belum ada publikasi/aktivasi pasangan. Tidak ada wire3 paralel. JSON publik sintetik yang dipakai adalah OpenAPI canonical PadiFlow `CYCLE-AUTHORITY-OPENAPI.json` dari handoff Library; adapter TeraFlow hanya mengonsumsi route v2 tersebut.

PadiFlow berwenang atas perintah, kuantitas barang yang tercatat dimuat, acuan bobot NORMATIF produk/kemasan, dan stok. TeraFlow satu-satunya pemilik bacaan timbangan, tara fisik, hasil ukur dan audit. Field legacy `berat_kg`/`aktual_siap` tidak diubah namanya di wire; artinya pada sumber PadiFlow adalah acuan normatif/catatan dimuat, bukan hasil pembacaan alat. Tambahan perintah bukan tambahan tercatat dimuat. Uji wajib mempertahankan bacaan asli saat acuan normatif8→10t.

## Satu skeleton dan adapter final

| Hal | Otoritas PadiFlow v2 | Adapter TeraFlow |
|---|---|---|
| Mulai fisik | POST `/api/actions/siklus-timbang/mulai`, UUID server | Operator wajib memakai UUID ini sebelum timbang pertama; tidak dibuat dari Save, pelat, tanggal atau draf lama. |
| Identitas tiket | UUID harus berada pada `timbangan_transaksi.kunci_kiriman` | Writer Native memakai UUID sumber sebagai kunci fisik. Kunci retry transport tetap terpisah. Binding `(company_id,siklus_id)` unik + tiket unik dalam transaksi yang sama. |
| Baca sumber | GET `/internal/pengiriman/v2/siklus/{cid}/muatan` | Route canonical dipertahankan. Semua penerima dan ID item sah diteruskan. `muatan_siklus_sah=false` menahan finalisasi/koreksi; tidak memakai hasil lama sebagai acuan baru. |
| Sumber v0 | Identitas ada, sumber/tiket bisa null | Native pertama boleh mencatat truk kosong; owner tidak ditebak dari aktor. Identitas penerima berasal dari sumber terkonfirmasi, bukan kolom bebas browser. |
| Binding pertama | POST `/api/actions/siklus-timbang/{cid}/tautkan-tiket`, peran Admin | Langkah eksplisit sesudah Native pertama commit. TeraFlow tidak mengakali akses Admin atau memakai API sesi sebagai service callback. Finalisasi menunggu pengakuan tiket yang sama. |
| Versi | `versi_sumber` integer; `sidik_sumber` dan `versi_tiket` hash opaque | Integer diteruskan sesuai tipe DTO. Kedua token disimpan/disalin utuh; Native revision/time tidak di-cast menjadi hash. Versi Native lokal hanya untuk konflik form sendiri. |
| Snapshot | PadiFlow memeriksa siklus, versi sumber dan sidik pada snapshot Native | `siklus_id`, `versi_sumber`, `sidik_sumber` disimpan atomik bersama hasil/koreksi. Source DTO dipetakan ke allowlist Native; field finansial tidak masuk proof/audit/browser. |
| Tara | Sumber menyatakan `otoritas_tara=teraflow_tersimpan`; tidak membawa master tare | Penyelesaian pertama memakai aturan kanonis TeraFlow. Koreksi acuan memakai tara/kemasan fisik yang tersimpan, bukan master terbaru. Hasil ukur dicek invariant sebelum commit. |
| Preview→Save | Source yang dikonfirmasi punya versi/sidik | Proof lokal mengikat source, aktor/perusahaan, UUID, tiket dan versi Native. Server membaca ulang sebelum lock; perubahan meminta konfirmasi ulang. |
| ACK | POST `/internal/pengiriman/v2/siklus/{cid}/konfirmasi` | Hanya payload canonical `kunci,tiket_id,versi_sumber,sidik_sumber,versi_tiket`. Hash frame peer dibaca SETELAH commit lokal dan dipersistenkan untuk retry, tanpa memegang lock tiket. |
| Jawaban ulang | `receipt` immutable berbeda dari keadaan current | Hanya top-level current `status=selaras`, tiket/sidik/versi/frame sama dan `muatan_siklus_sah=true` boleh menandai terkonfirmasi. Receipt historis sendiri tidak boleh menyalakan status hijau setelah sumber berubah. |

## Perilaku Native dan UI

Flag `TERAFLOW_SIKLUS_PENGIRIMAN_V2` default0. Irisan reguler KELUAR/PENGIRIMAN/DUA_KALI dan barang beras kemasan yang didukung authority; Pengiriman PK, Retur, Transfer, jasa, partai dan sekali timbang tidak dipaksakan masuk. Seluruh penerima sah dari kiriman dipertahankan. Tidak ada pencocokan nama/pelat/tanggal/jumlah, tidak ada backfill sejarah.

GET `/timbangan/timbang/PENGIRIMAN?siklus_pengiriman_id={UUID}` mengambil identitas PadiFlow; link siklus yang sudah punya tiket mengarah kembali ke tiket kanonis. Proof first-weigh memakai kunci sesi existing. Baru boleh menulis setelah source version masih cocok. Kunci retry baru dengan input fisik identik tidak menciptakan tiket kedua. Kunci/isi/aktor berbeda konflik jelas. Proof baru yang lama offline perlu refresh; receipt/binding yang sudah ditulis tetap dapat diulang tanpa menerbitkan siklus baru.

Timbang kedua, Simpan sementara dan queue/perangkat memakai writer/transport Native. Jalur final terikat membaca source UUID resmi; API tanpa konteks siklus tidak menjadi bypass. Saat flag aktif, pengiriman legacy tanpa binding tidak ditebak: finalisasi/refresh acuan ditahan dengan pesan jelas, sedangkan Simpan sementara tetap tersedia. Jangan mengaktifkan sebelum draf lama ditangani/drain secara eksplisit. Koreksi tidak membuat binding baru.

Koreksi dari Detail→Koreksi→Dokumen & muatan wajib membawa versi Native, UUID retry, alasan dan proof preview. Acuan item dipetakan menggunakan ID item asli; physical packaging/tara tetap. Baris acuan tambahan tidak diberi tara rekaan. Kalkulator Native memperbarui acuan dan selisih, sementara bacaan1/2, total tara, tara lain, hasil ukur dan tiket diperiksa tetap. Perubahan jenis/arah/pemilik tidak menjadi cara memindahkan siklus.

Receipt/outbox lokal durabel mempunyai status pending/confirmed, jejak aktor lokal dan aktor verifikasi. No-op juga melepas lock sebelum callback. Timeout, source stale, balasan tak cocok atau aktor legacy tanpa akun bersama tampil tertunda dan boleh dicoba ulang tanpa revisi/audit kedua. Detail siklus memakai fallback Native agar status durabel dan tombol retry jelas; tiket lain tetap semula. Label konfirmasi menyebut acuan tersimpan, bukan klaim bahwa sumber PadiFlow tidak pernah berubah sesudahnya. Script Koreksi terikat punya cache key tersendiri; SW/queue tidak diubah.

## Skema, flags dan rollback

Migration TeraFlow0052 hanya menambah dua tabel binding/receipt, constraint FK/unique dan timestamp. Tidak mengubah kolom hasil ukur lama. Downgrade menolak penghapusan jika binding/receipt terpakai. Migration PadiFlow0136 dan seluruh receipt harus dipertahankan pada rollback flags.

Sequence peluncuran berada pada koordinator Jimmy: kedua image mengenal head masing-masing; deploy bertahap flag0; uji bacaan lama/baru dan callback; drain legacy/no-ID; operator eksplisit `/mulai` sebelum Native pertama; baru aktivasi pasangan. Jangan campur writer #61 yang tidak menegakkan binding untuk ingress siklus baru. Rollback harus menghalangi ingress baru sambil mempertahankan pembacaan/receipt/0136/0052; reverse patch kode saja bukan rollback data yang aman. Belum ada klaim image lama yang hanya tahu0135 kompatibel dengan DB0136.

Uji gabungan memakai dua proses/app real dengan route/session/CSRF/writer dan runner migrasi resmi pada satu DB PostgreSQL loopback milik fixture. Source/ACK bukan lagi fixture protokol. Delapan kasus authority dan delta perusahaan kedua yang identik dari peer dipakai ulang; hanya proof pasangan baru dan delta adapter yang dijalankan.

Gerbang tersisa harus dilaporkan terpisah: exact kandidat Native dibekukan, bukti pasangan, operator launch/pre-first-weigh, browser390/1280, startup image dan rollback lama/baru. Jika peer belum mengirim UUID sebelum Native pertama atau token tidak cocok, berhenti pada kandidat; jangan membuat ID dari draf lama atau melemahkan stale guard. Tidak ada data produksi/Gunawan, biaya/akses baru atau CI penuh.

Binding pertama PadiFlow memakai Admin yang sah melalui sesi+CSRF existing. TeraFlow tidak meminjam cookie/token Admin dan tidak membuat endpoint internal baru. Status binding dibaca terpisah pada timbang kedua/Detail; pending menjelaskan tiket/UUID yang sama perlu ditautkan Admin, dan Simpan sementara tetap tersedia. ACK selaras hanya sinkronisasi acuan, bukan selesai transaksi/pengiriman atau mutasi saldo. Preview timbang kedua membawa segel source/aktor/versi Native/angka; Save yang sumbernya berubah meminta baca ulang.
