use crate::business::{ports::pengiriman_form::Repository,use_cases::pengiriman_form::Baca};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,use_case:&Baca<R>)->Response{
 crate::presentation::controllers::pengiriman_form::baca(request,use_case).await
}
