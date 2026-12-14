use crate::business::{ports::transfer_form::Repository,use_cases::transfer_form::Baca};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,use_case:&Baca<R>)->Response{
 crate::presentation::controllers::transfer_form::baca(request,use_case).await
}
