use crate::business::{models::akun::*,ports::akun::Repository,use_cases::akun::Baca};
use laravel::prelude::*;
use base64::{Engine,engine::general_purpose::URL_SAFE_NO_PAD};
pub async fn baca<R:Repository>(request:Request,uc:&Baca<R>)->Response{
 // Validate the existing signed path/tenant/expiry proof BEFORE extracting identity.
 if let Err(s)=crate::riwayat::bukti::<Pilihan>(&request,"/timbangan/api/v1/pengaturan/akun"){return gagal(s)}
 let signed=request.header("x-riwayat-proof").and_then(|v|URL_SAFE_NO_PAD.decode(v).ok()).and_then(|v|serde_json::from_slice::<serde_json::Value>(&v).ok());
 let Some(v)=signed else{return gagal(StatusCode::FORBIDDEN)};
 let Some(id)=v["actor"].as_i64().and_then(|v|i32::try_from(v).ok())else{return gagal(StatusCode::FORBIDDEN)};
 let Some(role)=v["role"].as_str()else{return gagal(StatusCode::FORBIDDEN)};
 match tokio::time::timeout(std::time::Duration::from_secs(3),uc.jalan(id,role)).await{
  Ok(Ok(data))=>([("cache-control","no-store")],Json(data)).into_response(),
  Ok(Err(Gagal::Akses))=>gagal(StatusCode::FORBIDDEN),_=>gagal(StatusCode::SERVICE_UNAVAILABLE)
 }
}
fn gagal(status:StatusCode)->Response{(status,[("cache-control","no-store")],Json(serde_json::json!({"code":"ACCOUNT_READ_UNAVAILABLE"}))).into_response()}
