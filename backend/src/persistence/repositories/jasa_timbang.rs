use crate::business::{models::jasa_timbang::*,ports::jasa_timbang::Repository};
pub struct Postgres;
impl Repository for Postgres{
 async fn baca(&self,p:Parameter,ruang:RuangTerverifikasi)->Result<DataMentah,Gagal>{
  crate::persistence::dao::jasa_timbang::baca(p,ruang).await.map_err(|_|Gagal::Pembacaan)?.ok_or(Gagal::Akses)
 }
}
