use crate::business::{models::timbang_kedua::*,ports::timbang_kedua::Repository};
pub struct Form<R>(pub R);
impl<R:Repository> Form<R>{pub async fn run(&self,p:Pilihan,room:RuangTerverifikasi)->Result<Snapshot,Gagal>{
 crate::business::services::timbang_kedua::validate(&p,&room)?;
 self.0.read(p,room).await
}}
#[cfg(test)]mod tests{
 use super::*;struct Never;
 impl Repository for Never{async fn read(&self,_:Pilihan,_:RuangTerverifikasi)->Result<Snapshot,Gagal>{panic!("invalid request reached storage")}}
 fn p()->Pilihan{Pilihan{id:1,actor:Actor{id:1,role:"PETUGAS".into(),token_version:1}}}
 fn room()->RuangTerverifikasi{RuangTerverifikasi{company_id:1,ruang_id:"synthetic".into()}}
 #[tokio::test]async fn actor_token_role_room_and_id_checked_before_repository(){
  let mut v=p();v.id=0;assert!(matches!(Form(Never).run(v,room()).await,Err(Gagal::Pilihan)));
  let mut v=p();v.actor.token_version=0;assert!(matches!(Form(Never).run(v,room()).await,Err(Gagal::Akses)));
  let mut v=p();v.actor.role="PELANGGAN".into();assert!(matches!(Form(Never).run(v,room()).await,Err(Gagal::Akses)));
  let mut r=room();r.company_id=0;assert!(matches!(Form(Never).run(p(),r).await,Err(Gagal::Akses)));
 }
}
