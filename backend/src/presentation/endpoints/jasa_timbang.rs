use crate::business::{ports::jasa_timbang::Repository,use_cases::jasa_timbang::Baca};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,use_case:&Baca<R>)->Response{
 crate::presentation::controllers::jasa_timbang::baca(request,use_case).await
}
