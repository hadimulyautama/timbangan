use crate::business::{ports::partai_form::Repository,use_cases::partai_form::Baca};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,uc:&Baca<R>)->Response{
 crate::presentation::controllers::partai_form::baca(request,uc).await
}
