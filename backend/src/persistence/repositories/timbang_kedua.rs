use crate::business::{models::timbang_kedua::*,ports::timbang_kedua::Repository};
pub struct Postgres;
impl Repository for Postgres{async fn read(&self,p:Pilihan,room:RuangTerverifikasi)->Result<Snapshot,Gagal>{
 crate::persistence::dao::timbang_kedua::read(p,room).await.map_err(|_|Gagal::Pembacaan)
}}
