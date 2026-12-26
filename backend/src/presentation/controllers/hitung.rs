//! Hitungan timbang tanpa membaca atau menulis database.
use crate::business::{models::hitung::Timbangan, services::hitung::hitung};
use laravel::prelude::*;
use serde_json::{Value, json};

#[laravel::input]
struct Isi { payload: String }

pub async fn hitung_banyak(request: Request) -> Response {
    let tanda = request.header("x-riwayat-signature").unwrap_or_default().to_owned();
    let Ok(isi) = request.json::<Isi>() else {
        return jawab(StatusCode::UNPROCESSABLE_ENTITY, Value::Null);
    };
    // Tanpa orang dan tanpa masa berlaku: hasilnya hanya bergantung pada isinya.
    if isi.payload.len() > 262_144 || !crate::riwayat::tanda_cocok(&tanda, &isi.payload) {
        return jawab(StatusCode::FORBIDDEN, Value::Null);
    }
    let Ok(daftar) = serde_json::from_str::<Vec<Timbangan>>(&isi.payload) else {
        return jawab(StatusCode::UNPROCESSABLE_ENTITY, Value::Null);
    };
    let hasil = daftar.iter()
        .map(|t| hitung(t).map_or_else(|galat| json!({"galat": galat}), |h| json!({"hasil": h})));
    jawab(StatusCode::OK, hasil.collect())
}

fn jawab(status: StatusCode, isi: Value) -> Response {
    (status, [("cache-control", "no-store")], Json(isi)).into_response()
}
