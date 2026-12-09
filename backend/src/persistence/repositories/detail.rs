use crate::business::{models::detail::*, ports::detail::Repository};
pub struct Postgres;
impl Repository for Postgres {
    async fn baca(&self, id: i32) -> Result<Rincian, Gagal> {
        crate::persistence::dao::detail::baca(id)
            .await
            .map_err(|_| Gagal::Pembacaan)
    }
}
