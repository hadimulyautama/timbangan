use crate::business::{models::detail::*, ports::detail::Repository, use_cases::detail::Detail};
use laravel::prelude::*;
pub async fn baca<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    let p = match crate::riwayat::bukti::<Pilihan>(&request, "/timbangan/api/v1/detail") {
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
