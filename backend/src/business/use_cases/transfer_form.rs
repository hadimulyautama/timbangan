use crate::business::{models::transfer_form::*,ports::transfer_form::Repository,services::transfer_form::{parameter,projection}};
pub struct Baca<R>(pub R);
impl<R:Repository>Baca<R>{
 pub async fn jalan(&self,p:Parameter,ruang:RuangTerverifikasi)->Result<DataMentah,Gagal>{
  parameter(&p)?;
  if ruang.company_id<=0 || ruang.ruang_id.is_empty(){return Err(Gagal::Akses)}
  projection(self.0.baca(p,ruang).await?)
 }
}

#[cfg(test)]mod tests{
 use super::*;
 fn p()->Parameter{Parameter{actor:Actor{id:1,role:"PETUGAS".into(),token_version:1},batas_hari:"2026-06-14".into(),kode_prefix:"TRF-20261214-UJI-".into()}}
 fn room()->RuangTerverifikasi{RuangTerverifikasi{company_id:2,ruang_id:"synthetic2".into()}}
 struct Never;impl Repository for Never{async fn baca(&self,_:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{panic!("invalid transfer input reached SQL")}}
 struct Accept;impl Repository for Accept{async fn baca(&self,_:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{Ok(serde_json::from_value(serde_json::json!({"contract":1,"kendaraan_sejarah":[],"kendaraan_master":[],"sopir":[],"aliases":[],"nomor_terpakai":[]})).unwrap())}}
 #[tokio::test]async fn trf_is_accepted_but_other_families_are_not(){assert!(Baca(Accept).jalan(p(),room()).await.is_ok());for prefix in ["MSK-","RTP-","RTS-","KLR-"]{let mut x=p();x.kode_prefix=format!("{}20261214-UJI-",prefix);assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);}}
 #[tokio::test]async fn invalid_actor_or_tenant_never_reaches_the_repository(){let mut x=p();x.actor.role="PELANGGAN".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Akses);let mut r=room();r.company_id=0;assert_eq!(Baca(Never).jalan(p(),r).await.unwrap_err(),Gagal::Akses);}
}
