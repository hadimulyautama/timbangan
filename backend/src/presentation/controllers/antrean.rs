use crate::business::{models::antrean::*, ports::antrean::Repository, use_cases::antrean::Daftar};
use laravel::prelude::*;
pub async fn daftar<R: Repository>(request: Request, use_case: &Daftar<R>) -> Response {
    let f = match crate::riwayat::bukti::<Filter>(&request, "/timbangan/api/v1/antrean/partai") {
        Ok(f) => f,
        Err(s) => return gagal(s),
    };
    match tokio::time::timeout(
        std::time::Duration::from_secs(3),
        use_case.jalan(LingkupBaca { sah: true }, f),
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
