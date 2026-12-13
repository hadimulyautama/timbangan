use crate::business::{models::pengiriman_form::*,ports::pengiriman_form::Repository,services::pengiriman_form::{parameter,projection}};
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
 fn ruang()->RuangTerverifikasi{RuangTerverifikasi{company_id:2,ruang_id:"tenant-synthetic-2".into()}}
 fn input()->Parameter{Parameter{actor:Actor{id:7,role:"PETUGAS".into(),token_version:2},batas_hari:"2026-06-16".into(),kode_prefix:"KLR-20261213-P1-".into()}}
 fn data()->DataMentah{DataMentah{contract:1,jenis:Some(serde_json::json!({"kode":"PENGIRIMAN","arah":"KELUAR"})),kendaraan_sejarah:vec![],kendaraan_master:vec![],sopir:vec![],aliases:vec![],nomor_terpakai:vec![]}}
 struct Never;impl Repository for Never{async fn baca(&self,_:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{panic!("invalid request reached persistence")}}
 #[tokio::test]async fn rejects_identity_role_date_and_prefix_before_query(){
  let mut p=input();p.actor.id=0;assert_eq!(Baca(Never).jalan(p,ruang()).await.unwrap_err(),Gagal::Akses);
  let mut p=input();p.actor.token_version=0;assert_eq!(Baca(Never).jalan(p,ruang()).await.unwrap_err(),Gagal::Akses);
  let mut p=input();p.actor.role="PELANGGAN".into();assert_eq!(Baca(Never).jalan(p,ruang()).await.unwrap_err(),Gagal::Akses);
  for date in ["2026-02-30","2026-1-1","0001-01-01"]{let mut p=input();p.batas_hari=date.into();assert_eq!(Baca(Never).jalan(p,ruang()).await.unwrap_err(),Gagal::Parameter)}
  let mut p=input();p.kode_prefix="MSK-20261213-P1-".into();assert_eq!(Baca(Never).jalan(p,ruang()).await.unwrap_err(),Gagal::Parameter);
 }
 struct Fake;impl Repository for Fake{async fn baca(&self,p:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{assert_eq!(p.actor.id,7);let mut d=data();d.nomor_terpakai=vec!["KLR-20261213-P1-002".into()];d.sopir=vec![Sopir{id:1,nama:"Pak Ａri".into()}];Ok(d)}}
 #[tokio::test]async fn returns_raw_values_without_normalization_or_allocation(){
  let d=Baca(Fake).jalan(input(),ruang()).await.unwrap();assert_eq!(d.sopir[0].nama,"Pak Ａri");assert_eq!(d.nomor_terpakai,["KLR-20261213-P1-002"]);assert!(d.kendaraan_master.is_empty());
  let json=serde_json::to_value(d).unwrap();assert_eq!(json.as_object().unwrap().len(),7);assert!(json.get("nomor_resmi").is_none());assert!(json.get("password_hash").is_none());
 }
 #[test]fn unavailable_rule_is_not_empty_success(){let mut d=data();d.jenis=None;assert_eq!(projection(d).unwrap_err(),Gagal::TidakDidukung);let mut d=data();d.jenis.as_mut().unwrap()["arah"]="MASUK".into();assert_eq!(projection(d).unwrap_err(),Gagal::TidakDidukung)}
 #[test]fn extra_proof_input_is_rejected_and_like_prefix_is_preserved(){let mut p=input();p.kode_prefix="KLR-20261213-P_%-".into();assert!(parameter(&p).is_ok());let mut v=serde_json::to_value(serde_json::json!({"actor":{"id":7,"role":"PETUGAS","token_version":2},"batas_hari":"2026-06-16","kode_prefix":"KLR-20261213-P1-"})).unwrap();v["allocate"]=true.into();assert!(serde_json::from_value::<Parameter>(v).is_err())}
 #[tokio::test]async fn tenant_context_is_required_and_forwarded_to_repository(){
  let p=input();assert_eq!(Baca(Never).jalan(p,RuangTerverifikasi{company_id:0,ruang_id:String::new()}).await.unwrap_err(),Gagal::Akses);
  struct Scoped;impl Repository for Scoped{async fn baca(&self,p:Parameter,r:RuangTerverifikasi)->Result<DataMentah,Gagal>{assert_eq!(p.actor.id,7);assert_eq!(r.company_id,2);assert_eq!(r.ruang_id,"tenant-synthetic-2");Ok(data())}}
  assert!(Baca(Scoped).jalan(input(),ruang()).await.is_ok());
 }

}
