use crate::business::{models::pengiriman_form::*,ports::pengiriman_form::Repository};
pub struct Postgres;
impl Repository for Postgres{
 async fn baca(&self,p:Parameter,ruang:RuangTerverifikasi)->Result<DataMentah,Gagal>{
  crate::persistence::dao::pengiriman_form::baca(p,ruang).await.map_err(|_|Gagal::Pembacaan)?.ok_or(Gagal::Akses)
 }
}
