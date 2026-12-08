use crate::antrean::persistence::repositories::Postgres;
use laravel::prelude::*;
pub async fn daftar(request: Request) -> Response {
    super::controllers::daftar(request, &Postgres).await
}
