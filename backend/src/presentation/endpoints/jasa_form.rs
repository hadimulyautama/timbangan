use crate::business::{ports::jasa_form::Repository,use_cases::jasa_form::Baca};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,use_case:&Baca<R>)->Response{
 crate::presentation::controllers::jasa_form::baca(request,use_case).await
}
