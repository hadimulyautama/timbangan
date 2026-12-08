use super::dao;
use crate::antrean::business::services::*;
pub struct Postgres;
impl Repository for Postgres {
    async fn halaman(&self, f: Filter) -> Result<Halaman, Gagal> {
        dao::baca(f)
            .await
            .map_err(|_| Gagal::Pembacaan)?
            .ok_or(Gagal::TidakDidukung)
    }
}
