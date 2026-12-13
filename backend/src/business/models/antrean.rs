use serde::{Deserialize, Serialize};
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Filter {
    pub halaman: i64,
    pub ukuran: i64,
}
#[derive(Debug, Serialize)]
pub struct Tiket {
    pub id: i32,
    pub kode: String,
    pub pihak: String,
    pub jenis_kode: String,
    pub arah: String,
    pub jasa: bool,
    pub berat_kg: String,
    pub waktu: String,
    pub langkah: i64,
}
#[derive(Debug, Serialize)]
pub struct Halaman {
    pub total: i64,
    pub truk: i64,
    pub partai: i64,
    pub halaman: i64,
    pub ukuran: i64,
    pub baris: Vec<Tiket>,
}
/// Separate contract: the released Partai payload stays unchanged.
#[derive(Debug, Serialize)]
pub struct TiketTruk {
    pub id: i32, pub kode: String, pub pihak: String, pub jenis_kode: String,
    pub arah: String, pub jasa: bool, pub nomor_polisi: Option<String>,
    pub waktu: String, pub waktu_sistem: Option<String>,
}
#[derive(Debug, Serialize)]
pub struct HalamanTruk {
    pub total: i64, pub truk: i64, pub partai: i64,
    pub halaman: i64, pub ukuran: i64, pub baris: Vec<TiketTruk>,
}
#[derive(Debug, PartialEq)]
pub enum Gagal {
    Akses,
    Filter,
    TidakDidukung,
    Pembacaan,
}
pub struct LingkupBaca {
    pub sah: bool,
}
