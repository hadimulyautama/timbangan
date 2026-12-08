use crate::antrean::business::{services::*, use_cases};
use laravel::prelude::*;
pub async fn daftar(request: Request, repo: &impl Repository) -> Response {
    let f = match crate::riwayat::bukti::<Filter>(&request, "/timbangan/api/v1/antrean/partai") {
        Ok(f) => f,
        Err(s) => return gagal(s),
    };
    match tokio::time::timeout(
        std::time::Duration::from_secs(3),
        use_cases::daftar(repo, LingkupBaca { sah: true }, f),
    )
    .await
    {
        Ok(Ok(h)) => (StatusCode::OK, [("cache-control", "no-store")], Json(h)).into_response(),
        Ok(Err(Gagal::Filter)) => gagal(StatusCode::UNPROCESSABLE_ENTITY),
        Ok(Err(Gagal::Akses)) => gagal(StatusCode::FORBIDDEN),
        _ => gagal(StatusCode::SERVICE_UNAVAILABLE),
    }
}
fn gagal(status: StatusCode) -> Response {
    (
        status,
        [("cache-control", "no-store")],
        Json(serde_json::json!({"code":"READER_UNAVAILABLE"})),
    )
        .into_response()
}
