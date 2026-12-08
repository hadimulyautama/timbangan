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
pub trait Repository {
    fn halaman(&self, filter: Filter) -> impl Future<Output = Result<Halaman, Gagal>> + Send;
}
pub fn validasi(f: &Filter) -> Result<(), Gagal> {
    if f.halaman < 1 || f.halaman > i32::MAX as i64 || ![10, 20, 50, 100].contains(&f.ukuran) {
        return Err(Gagal::Filter);
    }
    Ok(())
}
pub fn nomor_halaman(total: i64, f: &Filter) -> i64 {
    f.halaman.min(((total - 1).max(0) / f.ukuran) + 1)
}
