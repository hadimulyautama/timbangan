//! Pembaca pertama (Riwayat, acuan, master penimbangan), pindahan `rust-reader/`.
//! Kueri dan endpoint-nya masih satu berkas; pisahkan per lapisan saat diubah.
pub(crate) mod acuan;
pub(crate) mod master;
pub(crate) mod master_penimbangan;
pub(crate) mod riwayat;
