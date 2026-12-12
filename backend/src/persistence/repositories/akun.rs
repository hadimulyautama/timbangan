use crate::business::{models::akun::*,ports::akun::Repository};
pub struct Postgres;
impl Repository for Postgres{async fn baca(&self,id:i32)->Result<Option<Profil>,Gagal>{crate::persistence::dao::akun::baca(id).await.map_err(|_|Gagal::Pembacaan)}}
