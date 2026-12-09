use crate::business::{ports::detail::Repository, use_cases::detail::Detail};
use laravel::prelude::*;
pub async fn baca<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    crate::presentation::controllers::detail::baca(request, use_case).await
}
