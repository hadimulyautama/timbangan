use crate::business::models::antrean::*;
pub fn validasi(f: &Filter) -> Result<(), Gagal> {
    if f.halaman < 1 || f.halaman > i32::MAX as i64 || ![10, 20, 50, 100].contains(&f.ukuran) {
        return Err(Gagal::Filter);
    }
    Ok(())
}
pub fn nomor_halaman(total: i64, f: &Filter) -> i64 {
    f.halaman.min(((total - 1).max(0) / f.ukuran) + 1)
}
