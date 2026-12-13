use crate::business::{models::pengiriman_form::*,ports::pengiriman_form::Repository,use_cases::pengiriman_form::Baca};
use laravel::prelude::*;
use base64::{Engine,engine::general_purpose::URL_SAFE_NO_PAD};
pub const PROOF_PATH:&str="/timbangan/api/v1/pengiriman-ui/formulir";
fn identity_matches(signed:&serde_json::Value,p:&Parameter)->bool{
 signed["actor"].as_i64()==Some(p.actor.id.into()) && signed["role"].as_str()==Some(p.actor.role.as_str())
}
fn verified_context(signed:&serde_json::Value,p:&Parameter)->Option<RuangTerverifikasi>{
 if !identity_matches(signed,p){return None}
 let company_id=signed["company_id"].as_i64().filter(|id|*id>0)?;
 let ruang_id=signed["ruang_id"].as_str().filter(|id|!id.is_empty())?.to_string();
 Some(RuangTerverifikasi{company_id,ruang_id})
}
pub async fn baca<R:Repository>(request:Request,uc:&Baca<R>)->Response{
 let p=match crate::riwayat::bukti::<Parameter>(&request,PROOF_PATH){Ok(p)=>p,Err(s)=>return gagal(s)};
 // Decode identity only after the shared verifier accepted HMAC, tenant,
 // bounded expiry and exact path. Params cannot disagree with that identity.
 let signed=request.header("x-riwayat-proof").and_then(|s|URL_SAFE_NO_PAD.decode(s).ok()).and_then(|v|serde_json::from_slice::<serde_json::Value>(&v).ok());
 let Some(ruang)=signed.as_ref().and_then(|s|verified_context(s,&p))else{return gagal(StatusCode::FORBIDDEN)};
 match tokio::time::timeout(std::time::Duration::from_secs(3),uc.jalan(p,ruang)).await{
  Ok(Ok(d))=>([("cache-control","no-store")],Json(d)).into_response(),
  Ok(Err(Gagal::Akses))=>gagal(StatusCode::FORBIDDEN),
  Ok(Err(Gagal::Parameter))=>gagal(StatusCode::UNPROCESSABLE_ENTITY),
  _=>gagal(StatusCode::SERVICE_UNAVAILABLE)
 }
}
fn gagal(status:StatusCode)->Response{(status,[("cache-control","no-store")],Json(serde_json::json!({"code":"SHIPPING_FORM_READ_UNAVAILABLE"}))).into_response()}
#[cfg(test)]mod tests{use super::*;
 #[test]fn identity_must_match_the_verified_proof(){let p=Parameter{actor:Actor{id:7,role:"PETUGAS".into(),token_version:1},batas_hari:"2026-06-16".into(),kode_prefix:"KLR-20261213-P1-".into()};assert!(identity_matches(&serde_json::json!({"actor":7,"role":"PETUGAS"}),&p));for bad in[serde_json::json!({"actor":8,"role":"PETUGAS"}),serde_json::json!({"actor":7,"role":"ADMIN"})]{assert!(!identity_matches(&bad,&p))}}
 #[test]fn tenant_context_comes_only_from_the_verified_envelope(){
  let p=Parameter{actor:Actor{id:7,role:"PETUGAS".into(),token_version:1},batas_hari:"2026-06-16".into(),kode_prefix:"KLR-20261213-P1-".into()};
  let good=serde_json::json!({"actor":7,"role":"PETUGAS","company_id":2,"ruang_id":"tenant-synthetic-2"});
  let context=verified_context(&good,&p).unwrap();assert_eq!(context.company_id,2);assert_eq!(context.ruang_id,"tenant-synthetic-2");
  for key in ["actor","company_id","ruang_id"]{let mut bad=good.clone();bad[key]=serde_json::Value::Null;assert!(verified_context(&bad,&p).is_none());}
  let mut client=serde_json::json!({"actor":{"id":7,"role":"PETUGAS","token_version":1},"batas_hari":"2026-06-16","kode_prefix":"KLR-20261213-P1-"});client["company_id"]=2.into();assert!(serde_json::from_value::<Parameter>(client).is_err());
 }

}
