use crate::business::{models::detail::*, ports::detail::Repository};
pub struct Postgres;
impl Repository for Postgres {
    async fn baca(&self, id: i32) -> Result<Rincian, Gagal> {
        crate::persistence::dao::detail::baca(id)
            .await
            .map_err(|_| Gagal::Pembacaan)
    }
}

// V2 menambah truk Timbang Bebas; V1 tetap hanya Partai.
pub struct PostgresV2;
impl Repository for PostgresV2 {
    async fn baca(&self, id: i32) -> Result<Rincian, Gagal> {
        crate::persistence::dao::detail::baca_v2(id)
            .await
            .map_err(|_| Gagal::Pembacaan)
    }
}

// V3 hanya menambah lembar pemeriksaan selesai yang aman dibaca.
pub struct PostgresV3;
impl Repository for PostgresV3 {
    async fn baca(&self, id: i32) -> Result<Rincian, Gagal> {
        crate::persistence::dao::detail::baca_v3(id)
            .await
            .map_err(|_| Gagal::Pembacaan)
    }
}

pub struct PostgresPengiriman;
impl Repository for PostgresPengiriman{
    async fn baca(&self,id:i32)->Result<Rincian,Gagal>{
        crate::persistence::dao::detail::baca_pengiriman(id).await.map_err(|_|Gagal::Pembacaan)
    }
}

pub struct PostgresTransfer;
impl crate::business::ports::detail::TransferRepository for PostgresTransfer{
 async fn baca_transfer(&self,p:PilihanTransfer,room:crate::business::models::jasa_form::RuangTerverifikasi)->Result<Rincian,Gagal>{
  crate::persistence::dao::detail::baca_transfer(p,room).await.map_err(|_|Gagal::Pembacaan)
 }
}

pub struct PostgresLinked;
impl crate::business::ports::detail::LinkedRepository for PostgresLinked{
 async fn baca_linked(&self,p:PilihanTertaut,room:crate::business::models::jasa_form::RuangTerverifikasi)->Result<Rincian,Gagal>{crate::persistence::dao::detail::baca_linked(p,room).await.map_err(|_|Gagal::Pembacaan)}
}
