use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Periode {
    pub dari: String,
    pub sampai: String,
    pub status: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct Ringkasan {
    pub jumlah: i64,
    pub tiket_terbuka: i64,
    pub perlu_periksa: i64,
    pub pemeriksaan_terbuka: i64,
    pub masuk_kg: String,
    pub keluar_kg: String,
    pub total_barang_kg: String,
    pub total_selisih_kg: String,
    pub jumlah_pemeriksaan_terbuka: i64,
}

#[derive(Debug)]
pub enum Gagal { Akses, Periode, Pembacaan }
