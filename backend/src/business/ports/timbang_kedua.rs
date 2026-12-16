use crate::business::models::timbang_kedua::*;
pub trait Repository{async fn read(&self,p:Pilihan,room:RuangTerverifikasi)->Result<Snapshot,Gagal>;}
