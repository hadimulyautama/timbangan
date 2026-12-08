use crate::business::{models::antrean::*, ports::antrean::Repository};
use crate::persistence::dao::antrean as dao;
pub struct Postgres;
impl Repository for Postgres {
    async fn halaman(&self, f: Filter) -> Result<Halaman, Gagal> {
        dao::baca(f)
            .await
            .map_err(|_| Gagal::Pembacaan)?
            .ok_or(Gagal::TidakDidukung)
    }
}
