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
