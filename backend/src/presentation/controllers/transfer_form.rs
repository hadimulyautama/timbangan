use crate::business::{models::transfer_form::*,ports::transfer_form::Repository,use_cases::transfer_form::Baca};
use laravel::prelude::*;
use base64::{Engine,engine::general_purpose::URL_SAFE_NO_PAD};
pub const PROOF_PATH:&str="/timbangan/api/v1/transfer-ui/pendukung";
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
 let path=PROOF_PATH;
 let p=match crate::riwayat::bukti::<Parameter>(&request,path){Ok(p)=>p,Err(s)=>return gagal(s)};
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
fn gagal(status:StatusCode)->Response{(status,[("cache-control","no-store")],Json(serde_json::json!({"code":"TRANSFER_FORM_READ_UNAVAILABLE"}))).into_response()}
