# Rust Barang Masuk hasil samping tanpa antrean

Paket ini melengkapi lantai receipt Native98. Timbang pertama dan Simpan sementara HTML hasil samping reguler dapat memakai Rust, lalu Selesai memakai writer Rust existing. Cakupan supplier tersimpan,MASUK/DUA_KALI nonjasa,UUID kanonis,tanpa link: MENIR_MASUK,BEKATUL_MASUK,REJECT_MASUK,HS_<15 HEX>_MASUK yang aktif pada saat timbang pertama. Karung/curah memakai aturan snapshot awal.

## Mode eksplisit dan identitas

TERAFLOW_RUST_PLAIN_EXTERNAL_INCOMING default1 dengan capability first_regular_plain_external_v1 dan second_regular_plain_external_draft_v1; kedua flag receipt Native global/external juga harus aktif. Wire plain=true,queued=false,plain_external=true mengizinkan mode baru. DraftPlainExternal terpisah dari draft antrean dan plain internal97. Backend juga memeriksa flag dan scope sebelum mutasi baru.

Kendaraan/sopir baru dan alias terkonfirmasi memakai descriptor serta transaksi identitas resmi existing. allow_external hanya diberikan dari gateway plain external yang capability-nya siap; default resolver/vehicle policy tetap sempit. Rust mengunci alias,snapshot dan unique master sebelum menulis. Tidak membuat alias baru,tidak menebak identitas,dan perubahan target alias sesudah preflight ditolak409.

Perlu dibedakan: antrean hasil samping dengan master tersimpan tetap Rust existing. Identitas baru/alias pada antrean external tetap pada batas Native sebelumnya; paket ini memperluas identitas pada mode plain saja. Tidak mengubah transport UI menjadi antrean atau memaksa klien tanpa UUID ke Rust.

## Receipt dan transaksi

Receipt existing mengikat actor,scope,route dan sidik payload. Nomor resmi,master,tiket,muatan,audit,proses dan jawaban commit atomik. Intent sama retry/paralel/ACK hilang satu tiket/audit aksi;dua intent sah tetap terpisah meski berbagi satu master. Pending receipt yang bukan reservasi sendiri ditahan503. Setelah RPC dikirim tidak ada fallback Native atau key pengganti.

Proof formulir Native98 dibaca sebelum draft baru pada timezone Native; rencana/snapshot Rust UTC tetap kanonis. Receipt commit direplay sebelum pemeriksaan versi/flag. Link/pointer integrasi diperiksa di gateway dan di bawah lock tiket. Katalog yang berubah setelah timbang pertama tidak mengganti snapshot/tara/bacaan asli. Scope terikat,Pengiriman,Retur tertaut,TransferPK,stok/order/receipt PadiFlow,skema dan perangkat tidak diubah.

## Cutover dan rollback

Flag writer0 atau capability/proses belum siap memilih Native98 sebelum RPC. Exact source98 dapat membaca receipt Rust dan membuat receipt Native baru yang dibaca Rust. Skema0052 dan data dipertahankan. Source97 bukan rollback plain external yang aman.

Empat cutover fixture mempertahankan origin/tab/key:antrean first Native390/draft React1280 serta dua formulir plain Native98,termasuk identitas baru yang baru didaftarkan saat dikirim setelah update. Draft Native98 membawa proof yang tetap sah. Kiriman97 lama yang sudah menyimpan angka kedua tanpa receipt/proof tetap ditahan tanpa retry buta atau receipt fiktif. Klien tanpa UUID tetap legacy.

## Bukti

scripts/rust_save/external_plain_rust_entry.py melalui runner disposable PostgreSQL existing menyediakan fase api,gates,access,browser,recovery. API memeriksa lima kode×karung/curah serta seluruh kode dengan master baru/alias hingga Selesai,parity Native98,dua intent/master bersama,retry/paralel,ACK,rollback atomik,validasi HTML dan batas antrean existing. Gate memeriksa scope/actor/entitlement,flag backend/capability/old sidecar,pending,versi,timezone,link dan stale alias. Browser no-JS390/1280 klik alur lengkap dengan recovery ACK sampai Detail/Riwayat. Hanya delta sintetis dan gerbang resmi,no full CI atau uji transaksi produksi/Beta;perangkat/iPhone/printer fisik belum diuji.

React/form normal,aset,antrean,Native98 floor dan perhitungan/hasil ukur tetap sama. Dokumen ini bukan klaim seluruh aplikasi telah Rust; jalur legacy/transport dan integrasi lain tetap memerlukan kontrak masing-masing.
