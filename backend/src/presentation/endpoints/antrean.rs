use crate::business::{ports::antrean::Repository, use_cases::antrean::Daftar};
use laravel::prelude::*;
pub async fn daftar<R: Repository>(request: Request, use_case: &Daftar<R>) -> Response {
    crate::presentation::controllers::antrean::daftar(request, use_case).await
}
