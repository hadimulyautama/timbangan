use crate::business::{models::partai_form::*,ports::partai_form::Repository,services::partai_form::{parameter,projection}};
pub struct Baca<R>(pub R);
impl<R:Repository>Baca<R>{
 pub async fn jalan(&self,p:Parameter,ruang:RuangTerverifikasi)->Result<DataMentah,Gagal>{
  parameter(&p)?;if ruang.company_id<=0||ruang.ruang_id.is_empty(){return Err(Gagal::Akses)}
  let id=p.id;projection(self.0.baca(p,ruang).await?,id)
 }
}

#[cfg(test)]mod tests{
 use super::*;
 struct Never;impl Repository for Never{async fn baca(&self,_:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{panic!("invalid identity reached SQL")}}
 fn p()->Parameter{Parameter{actor:Actor{id:1,role:"PETUGAS".into(),token_version:1},id:3}}
 fn room()->RuangTerverifikasi{RuangTerverifikasi{company_id:1,ruang_id:"synthetic".into()}}
 #[tokio::test]async fn invalid_role_identity_and_tenant_fail_before_SQL(){let mut x=p();x.actor.role="PELANGGAN".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Akses);let mut x=p();x.id=0;assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);let mut r=room();r.company_id=0;assert_eq!(Baca(Never).jalan(p(),r).await.unwrap_err(),Gagal::Akses);}
 #[test]fn missing_and_native_never_carry_a_ticket(){assert!(projection(DataMentah{state:"missing".into(),ticket:None},3).is_ok());assert!(projection(DataMentah{state:"unknown".into(),ticket:None},3).is_err());}
}
