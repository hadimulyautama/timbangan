use crate::business::{models::antrean::*, ports::antrean::{Repository,RepositoryTruk}};
use crate::persistence::dao::antrean as dao;
pub struct Postgres;
pub struct PostgresTruk;
impl RepositoryTruk for PostgresTruk {
    async fn halaman_truk(&self, f: Filter) -> Result<HalamanTruk, Gagal> {
        dao::baca_truk(f).await.map_err(|_|Gagal::Pembacaan)?.ok_or(Gagal::TidakDidukung)
    }
}
impl Repository for Postgres {
    async fn halaman(&self, f: Filter) -> Result<Halaman, Gagal> {
        dao::baca(f)
            .await
            .map_err(|_| Gagal::Pembacaan)?
            .ok_or(Gagal::TidakDidukung)
    }
}
