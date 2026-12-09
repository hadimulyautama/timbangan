use crate::business::{models::rekap::*,ports::rekap::Repository,use_cases::rekap::Rekap};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,uc:&Rekap<R>)->Response{
    let p=match crate::riwayat::bukti_admin::<Periode>(&request,"/timbangan/api/v1/rekap") {Ok(p)=>p,Err(s)=>return gagal(s)};
    match tokio::time::timeout(std::time::Duration::from_secs(3),uc.jalan(true,p)).await {
        Ok(Ok(r))=>(StatusCode::OK,[("cache-control","no-store")],Json(r)).into_response(),
        Ok(Err(Gagal::Akses))=>gagal(StatusCode::FORBIDDEN),
        Ok(Err(Gagal::Periode))=>gagal(StatusCode::UNPROCESSABLE_ENTITY),
        _=>gagal(StatusCode::SERVICE_UNAVAILABLE),
    }
}
fn gagal(s:StatusCode)->Response{(s,[("cache-control","no-store")],Json(serde_json::json!({"code":"READER_UNAVAILABLE"}))).into_response()}
