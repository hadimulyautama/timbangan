# Rust untuk Barang Masuk reguler tanpa antrean

Paket ini melengkapi lantai receipt Native #96: timbang pertama dan Simpan sementara HTML reguler dapat memakai transaksi Rust yang sama dengan jalur antrean, kemudian Selesai memakai writer Rust existing. Formulir, transport HTML, perangkat, perhitungan, skema0052 dan kontrak PadiFlow tetap sama.

## Cakupan dan pilihan penulis

Hanya UUID intent kanonis pada MASUK/DUA_KALI nonjasa dengan supplier tersimpan: GABAH_BASAH, GABAH_KERING, BERAS_PK, BROKEN_MASUK, BERAS_MASUK. Tidak mencakup Partai Kecil, hasil samping eksternal, retur/pengiriman/batch/binding/transfer tertaut atau jalur tanpa identitas intent. Master sopir/kendaraan baru tetap menggunakan resolver dan transaksi identitas resmi yang telah ada.

TERAFLOW_RUST_PLAIN_INCOMING default1; kedua flag writer asal dan TERAFLOW_NATIVE_PLAIN_RECEIPT juga harus aktif. Capability first_regular_plain_v1 dan second_regular_plain_draft_v1 wajib ada sebelum mengirim. Jika proses/capability/flag tidak siap sebelum RPC, Native #96 tetap menangani intent dengan receipt. Sidecar #96 tidak menerima rencana plain baru. Tidak ada fallback Native setelah RPC dikirim atau commit belum pasti.

Backend memisahkan plain=true/queued=false dari protokol antrean lama. DraftPlain hanya menerima aksi sementara reguler terbuka. Receipt commit dibaca sebelum flag writer sehingga retry tetap berfungsi saat penulis baru ditahan. Health X-TeraFlow-Plain-Incoming-Writer bernilai laravel-rust-ready bila kedua gate siap; header Native kompatibel tetap tersedia.

## Kesetaraan transaksi

Tabel receipt dan batas unit kerja existing dipakai bersama: nomor resmi, master, tiket, semua muatan, audit, proses bersama dan jawaban commit atomik. INSERT ON CONFLICT RETURNING membedakan reservasi sendiri dengan pending milik request sebelumnya. Receipt pending kosong ditahan503; tidak diteruskan ke writer lain.

Actor, scope perusahaan, route dan sidik payload tetap wajib sama. Dua intent sah dengan angka identik mendapat tiket/nomor berbeda. Retry paralel dari intent yang sama kembali ke satu tiket dan satu audit aksi. Simpan sementara yang memang baru dengan key baru tetap menjadi aksi audit terpisah.

Proof formulir Native #96 diperiksa sebelum draft baru, pada snapshot dalam timezone Native; rencana Rust memakai snapshot UTC existing. Receipt yang sudah commit dapat direplay meski tiket telah selesai. Native/Rust membandingkan versi/config/auth dan Rust mengulang pemeriksaan scope/pointer integrasi di bawah lock tiket. Receipt, identitas atau audit tidak boleh tertinggal bila unit gagal.

Input domain tidak valid sebelum RPC mempertahankan parser/pesan HTML Native; belum ada commit. Setelah RPC, jawaban gagal/ambigu tetap HTML dengan payload/key asal dan tidak menjalankan writer kedua. ACK hilang sesudah commit ditampilkan503 lalu tombol kiriman yang sama membaca receipt kanonis.

## Cutover dan rollback

Antrean existing tetap mengirim JSON dan capability lama; transport HTML tidak dipaksa masuk antrean. Formulir #96 yang terbuka sebelum update tetap dapat dikirim dengan key/proof asal. Antrean offline #96 dalam tab/origin yang sama tetap diselesaikan setelah update.

Rollback yang didukung ialah menahan flag Rust plain atau kembali ke source/image #96 dengan skema0052/data dipertahankan. #96 dapat replay receipt Rust serta membuat receipt Native baru, yang selanjutnya dibaca Rust. #95 bukan lantai rollback plain yang aman karena belum memahami receipt Simpan sementara.

Klien tanpa UUID/non-UUID tetap pada layanan legacy, tanpa klaim idempotensi baru. Kiriman plain lama yang sudah menyimpan angka kedua tanpa proof/receipt tetap ditahan untuk pemeriksaan, tanpa tombol retry buta atau ID pengganti. Lihat docs/native-plain-receipt.md.

## Verifikasi

Runner scripts/rust_save/run.py dengan UJI_SAVE_ENTRY=regular_plain_entry.py menyediakan fase api, gates, access, browser, recovery pada PostgreSQL disposable milik uji. Masing-masing dibatasi ke loopback fixture. Fase api/gates memeriksa dua perusahaan, lima komoditas, native/Rust parity, retry/paralel, dua intent sah, ACK, rollback atomik, master/aktor/versi, pending dan pointer integrasi. Browser Chromium no-JS390/1280 memakai formulir hingga Detail/Riwayat; recovery memakai source #96 dan tab/key asal, termasuk antrean offline.

Hanya delta serta gerbang wajib; bukti identik Native #96 dan jalur final/antrean lama digunakan kembali. Tidak ada uji transaksi produksi/Beta, CI penuh, atau klaim iPhone/perangkat/printer fisik.
