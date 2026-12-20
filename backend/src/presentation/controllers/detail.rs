use crate::business::{models::detail::*, ports::detail::Repository, use_cases::detail::Detail};
use laravel::prelude::*;
pub async fn baca<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    baca_path(request, use_case, "/timbangan/api/v1/detail").await
}
pub async fn baca_v2<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    baca_path(request, use_case, "/timbangan/api/v2/detail").await
}
async fn baca_path<R: Repository>(request: Request, use_case: &Detail<R>, path: &str) -> Response {
    // Protokol bukti tetap v1; path bertanda tangan mencegah replay lintas API.
    let p = match crate::riwayat::bukti::<Pilihan>(&request, path) {
        Ok(p) => p,
        Err(s) => return gagal(s),
    };
    match tokio::time::timeout(std::time::Duration::from_secs(3), use_case.jalan(true, p)).await {
        Ok(Ok(r)) => (StatusCode::OK, [("cache-control", "no-store")], Json(r)).into_response(),
        Ok(Err(Gagal::Akses)) => gagal(StatusCode::FORBIDDEN),
        Ok(Err(Gagal::Pilihan)) => gagal(StatusCode::UNPROCESSABLE_ENTITY),
        _ => gagal(StatusCode::SERVICE_UNAVAILABLE),
    }
}
fn gagal(s: StatusCode) -> Response {
    (
        s,
        [("cache-control", "no-store")],
        Json(serde_json::json!({"code":"READER_UNAVAILABLE"})),
    )
        .into_response()
}

pub async fn baca_v3<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    baca_path(request, use_case, "/timbangan/api/v3/detail").await
}

pub async fn baca_pengiriman<R:Repository>(request:Request,use_case:&Detail<R>)->Response{
    baca_path(request,use_case,"/timbangan/api/v1/detail-pengiriman").await
}

pub async fn baca_transfer<R:crate::business::ports::detail::TransferRepository>(request:Request,uc:&crate::business::use_cases::detail::DetailTransfer<R>)->Response{
 use base64::{Engine,engine::general_purpose::URL_SAFE_NO_PAD};
 let p=match crate::riwayat::bukti::<PilihanTransfer>(&request,"/timbangan/api/v1/detail-transfer"){Ok(p)=>p,Err(s)=>return gagal(s)};
 let signed=request.header("x-riwayat-proof").and_then(|s|URL_SAFE_NO_PAD.decode(s).ok()).and_then(|v|serde_json::from_slice::<serde_json::Value>(&v).ok());
 let Some(s)=signed else{return gagal(StatusCode::FORBIDDEN)};
 if s["actor"].as_i64()!=Some(p.actor.id.into())||s["role"].as_str()!=Some(p.actor.role.as_str()){return gagal(StatusCode::FORBIDDEN)}
 let room=crate::business::models::jasa_form::RuangTerverifikasi{company_id:s["company_id"].as_i64().unwrap_or(0),ruang_id:s["ruang_id"].as_str().unwrap_or("").into()};
 match tokio::time::timeout(std::time::Duration::from_secs(3),uc.jalan(p,room)).await{
  Ok(Ok(r))=>(StatusCode::OK,[("cache-control","no-store")],Json(r)).into_response(),
  Ok(Err(Gagal::Akses))=>gagal(StatusCode::FORBIDDEN),Ok(Err(Gagal::Pilihan))=>gagal(StatusCode::UNPROCESSABLE_ENTITY),_=>gagal(StatusCode::SERVICE_UNAVAILABLE)
 }
}

pub async fn baca_linked<R:crate::business::ports::detail::LinkedRepository>(request:Request,uc:&crate::business::use_cases::detail::DetailTertaut<R>)->Response{
 use base64::{Engine,engine::general_purpose::URL_SAFE_NO_PAD};
 let p=match crate::riwayat::bukti::<PilihanTertaut>(&request,"/timbangan/api/v1/detail-tertaut"){Ok(p)=>p,Err(s)=>return gagal(s)};
 let signed=request.header("x-riwayat-proof").and_then(|s|URL_SAFE_NO_PAD.decode(s).ok()).and_then(|v|serde_json::from_slice::<serde_json::Value>(&v).ok());
 let Some(s)=signed else{return gagal(StatusCode::FORBIDDEN)};
 if s["actor"].as_i64()!=Some(p.actor.id.into())||s["role"].as_str()!=Some(p.actor.role.as_str()){return gagal(StatusCode::FORBIDDEN)}
 let room=crate::business::models::jasa_form::RuangTerverifikasi{company_id:s["company_id"].as_i64().unwrap_or(0),ruang_id:s["ruang_id"].as_str().unwrap_or("").into()};
 match tokio::time::timeout(std::time::Duration::from_secs(3),uc.jalan(p,room)).await{
  Ok(Ok(r))=>(StatusCode::OK,[("cache-control","no-store")],Json(r)).into_response(),
  Ok(Err(Gagal::Akses))=>gagal(StatusCode::FORBIDDEN),Ok(Err(Gagal::Pilihan))=>gagal(StatusCode::UNPROCESSABLE_ENTITY),_=>gagal(StatusCode::SERVICE_UNAVAILABLE)
 }
}
