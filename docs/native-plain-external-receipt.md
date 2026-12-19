# Receipt Native untuk Barang Masuk hasil samping tanpa antrean

Paket ini menyediakan lantai rollback untuk alur reguler hasil samping: MENIR_MASUK, BEKATUL_MASUK, REJECT_MASUK dan HS_<15 HEX>_MASUK dari katalog aktif, supplier tersimpan, MASUK/DUA_KALI nonjasa dan UUID intent kanonis. Bukan Partai Kecil, Retur/pengiriman/transfer atau binding tertaut.

Timbang pertama dan Simpan sementara HTML kini membungkus layanan Native yang sama dengan receipt existing dan komit=False. Selesai Rust existing tetap pada jalurnya; jika sidecar mati, Native kompatibel dapat menuntaskan loop. Tidak mengubah perhitungan/karung/curah, hasil fisik/tara, master identity semantics, perangkat, skema atau stok/receipt PadiFlow.

## Kontrak

Satu kunci mengikat actor,route,payload dan jawaban kanonis. Nomor,master baru,tiket,muatan,audit,proses dan receipt commit atomik. Retry paralel identik tidak menambah tiket/audit; dua intent sah tetap mendapat nomor/tiket masing-masing. Draft dengan key baru tetap aksi berbeda. Receipt pending ditahan dan tidak dijalankan writer kedua.

Form kedua memperoleh proof snapshot v1 existing yang terikat key/actor/scope/route. Perubahan snapshot ditolak409; setelah commit replay receipt diperiksa dahulu. Snapshot aturan timbang awal tetap authoritative walau nama/bentuk/aktif katalog kemudian berubah. Karung/curah mengikuti snapshot asli, bukan menafsirkan ulang katalog terbaru.

Kiriman plain lama yang sudah menyimpan angka kedua tanpa proof/receipt ditahan503, tanpa receipt fiktif atau tombol retry buta. Tanpa UUID/non-UUID tetap Native legacy; tidak mengarang identitas aksi dari nama/plat/tanggal/angka.

## Flag dan rollback

TERAFLOW_NATIVE_PLAIN_EXTERNAL_RECEIPT default1 bersama flag Native receipt global. Nilai0 tetap membaca/replay receipt commit tetapi menahan intent Native hasil samping baru. Health X-TeraFlow-Native-Plain-External-Receipt bernilai native-ready atau replay-only. Flag internal/Rust97 tidak diubah.

Predicate native_plain._regular default tetap internal; perlu external=True untuk scope eksternal. Dengan begitu writer Rust97 tidak diam-diam menerima draft eksternal yang belum didukung oleh capability-nya.

Source/image97 belum memahami receipt draft hasil samping plain; jangan memakainya sebagai rollback sesudah receipt baru aktif. Paket kompatibilitas ini punya nilai mandiri mencegah audit ganda, lalu menjadi lantai untuk migrasi Rust hasil samping berikutnya. Rollback aman memakai kode kompatibel ini, skema0052 dan data dipertahankan; flag replay-only tidak kembali ke writer lama.

## Bukti

scripts/rust_save/external_plain_entry.py melalui runner PostgreSQL disposable existing: lima kode sintetis karung/curah, Native plain versus antrean Rust hingga Selesai, snapshot katalog dibekukan, retry/paralel,dua intent sah,ACK hilang,master baru/alias terkonfirmasi,rollback audit/nomor/master/receipt,akses dua perusahaan,proof stale,klien lama dan sidecar mati. Chromium no-JS390/1280 mengklik first→sementara→retry ACK→Selesai→Detail/Riwayat.

Binary Rust,form normal/aset,layanan Native inti,antrean dan kontrak integrasi tetap identik; gunakan bukti97 yang identik. Hanya fixture sintetis milik tes,no full CI/no write produksi/Beta. Perangkat/iPhone/printer fisik belum diuji.
