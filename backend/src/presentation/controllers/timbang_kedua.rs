use crate::business::{models::timbang_kedua::*,ports::timbang_kedua::Repository,use_cases::timbang_kedua::Form};
use laravel::prelude::*;
use base64::{Engine,engine::general_purpose::URL_SAFE_NO_PAD};
fn fail(s:StatusCode)->Response{(s,[("cache-control","no-store")],Json(serde_json::json!({"code":"READER_UNAVAILABLE"}))).into_response()}
pub async fn read<R:Repository>(request:Request,uc:&Form<R>)->Response{
 let p=match crate::riwayat::bukti::<Pilihan>(&request,"/timbangan/api/v1/timbang-kedua"){Ok(p)=>p,Err(s)=>return fail(s)};
 let signed=request.header("x-riwayat-proof").and_then(|s|URL_SAFE_NO_PAD.decode(s).ok()).and_then(|v|serde_json::from_slice::<serde_json::Value>(&v).ok());
 let Some(s)=signed else{return fail(StatusCode::FORBIDDEN)};
 if s["actor"].as_i64()!=Some(p.actor.id.into())||s["role"].as_str()!=Some(p.actor.role.as_str()){return fail(StatusCode::FORBIDDEN)}
 let room=RuangTerverifikasi{company_id:s["company_id"].as_i64().unwrap_or(0),ruang_id:s["ruang_id"].as_str().unwrap_or("").into()};
 match tokio::time::timeout(std::time::Duration::from_secs(3),uc.run(p,room)).await{
  Ok(Ok(r))=>(StatusCode::OK,[("cache-control","no-store")],Json(r)).into_response(),
  Ok(Err(Gagal::Akses))=>fail(StatusCode::FORBIDDEN),Ok(Err(Gagal::Pilihan))=>fail(StatusCode::UNPROCESSABLE_ENTITY),_=>fail(StatusCode::SERVICE_UNAVAILABLE)
 }
}
