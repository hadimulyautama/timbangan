use crate::business::{models::retur_form::*,ports::retur_form::Repository,services::retur_form::{parameter,parameter_keluar,projection}};
pub struct Baca<R>(pub R);
impl<R:Repository>Baca<R>{
 pub async fn jalan(&self,p:Parameter,ruang:RuangTerverifikasi)->Result<DataMentah,Gagal>{
  self.validated(p,ruang,false).await
 }
 pub async fn jalan_keluar(&self,p:Parameter,ruang:RuangTerverifikasi)->Result<DataMentah,Gagal>{
  self.validated(p,ruang,true).await
 }
 async fn validated(&self,p:Parameter,ruang:RuangTerverifikasi,keluar:bool)->Result<DataMentah,Gagal>{
  if keluar{parameter_keluar(&p)?}else{parameter(&p)?};
  if ruang.company_id<=0 || ruang.ruang_id.is_empty(){return Err(Gagal::Akses)}
  projection(self.0.baca(p,ruang).await?)
 }
}
#[cfg(test)]mod tests{
 use super::*;
 fn room()->RuangTerverifikasi{RuangTerverifikasi{company_id:2,ruang_id:"synthetic-2".into()}}
 fn p()->Parameter{Parameter{actor:Actor{id:7,role:"PETUGAS".into(),token_version:1},batas_hari:"2026-06-16".into(),kode_prefix:"RTP-20261213-P1-".into()}}
 struct Never;impl Repository for Never{async fn baca(&self,_:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{panic!("invalid input reached SQL")}}
 #[tokio::test]async fn local_input_denies_foreign_role_prefix_date_and_missing_tenant(){
  let mut x=p();x.kode_prefix="KLR-20261213-P1-".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);
  let mut x=p();x.actor.role="PELANGGAN".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Akses);
  let mut x=p();x.batas_hari="2026-02-30".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);
  let mut x=room();x.company_id=0;assert_eq!(Baca(Never).jalan(p(),x).await.unwrap_err(),Gagal::Akses);
 }
 struct Accept;impl Repository for Accept{async fn baca(&self,_:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{Ok(serde_json::from_value(serde_json::json!({"contract":1,"kendaraan_sejarah":[],"kendaraan_master":[],"sopir":[],"aliases":[],"nomor_terpakai":[]})).unwrap())}}
 #[tokio::test]async fn signed_return_prefix_is_accepted_but_other_family_rejected(){assert!(Baca(Accept).jalan(p(),room()).await.is_ok());let mut x=p();x.kode_prefix="MSK-20261213-P1-".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);}
 #[tokio::test]async fn outgoing_rts_is_bound_to_its_own_read_direction(){
  let mut x=p();x.kode_prefix="RTS-20261213-P1-".into();assert!(Baca(Accept).jalan_keluar(x,room()).await.is_ok());
  let mut x=p();x.kode_prefix="RTS-20261213-P1-".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);
  assert_eq!(Baca(Never).jalan_keluar(p(),room()).await.unwrap_err(),Gagal::Parameter);
 }

}
