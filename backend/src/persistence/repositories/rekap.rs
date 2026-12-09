use crate::business::{models::rekap::*,ports::rekap::Repository};
pub struct Postgres;
impl Repository for Postgres {
    async fn baca(&self,p:Periode)->Result<Ringkasan,Gagal>{crate::persistence::dao::rekap::baca(p).await.map_err(|_|Gagal::Pembacaan)}
}
