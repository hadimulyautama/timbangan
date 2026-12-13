use crate::business::{models::jasa_form::*,ports::jasa_form::Repository,services::jasa_form::{parameter,projection}};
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
 fn room()->RuangTerverifikasi{RuangTerverifikasi{company_id:2,ruang_id:"synthetic-2".into()}}
 fn p()->Parameter{Parameter{actor:Actor{id:7,role:"PETUGAS".into(),token_version:1},batas_hari:"2026-06-16".into(),kode_prefix:"MSK-20261213-P1-".into()}}
 struct Never;impl Repository for Never{async fn baca(&self,_:Parameter,_:RuangTerverifikasi)->Result<DataMentah,Gagal>{panic!("invalid input reached SQL")}}
 #[tokio::test]async fn local_input_denies_foreign_role_prefix_date_and_missing_tenant(){
  let mut x=p();x.kode_prefix="KLR-20261213-P1-".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);
  let mut x=p();x.actor.role="PELANGGAN".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Akses);
  let mut x=p();x.batas_hari="2026-02-30".into();assert_eq!(Baca(Never).jalan(x,room()).await.unwrap_err(),Gagal::Parameter);
  let mut x=room();x.company_id=0;assert_eq!(Baca(Never).jalan(p(),x).await.unwrap_err(),Gagal::Akses);
 }
 #[test]fn strict_projection_has_no_owner_orders_or_official_number(){
  let raw=serde_json::json!({"contract":1,"kendaraan_sejarah":[],"kendaraan_master":[],"sopir":[],"aliases":[],"nomor_terpakai":["MSK-20261213-P1-002"]});
  let d:DataMentah=serde_json::from_value(raw.clone()).unwrap();assert!(projection(d).is_ok());
  for key in ["jenis","pelanggan","pesanan","nomor_resmi"]{let mut bad=raw.clone();bad[key]=serde_json::json!([]);assert!(serde_json::from_value::<DataMentah>(bad).is_err());}
 }
 #[test]fn local_sql_is_readonly_and_does_not_access_padiflow_master(){let sql=crate::persistence::dao::jasa_form::SQL;for table in ["FROM pelanggan","FROM jasa","JOIN pelanggan","INSERT","UPDATE","DELETE"]{assert!(!sql.contains(table));}assert!(!sql.contains("timbangan_jenis"));}
}
