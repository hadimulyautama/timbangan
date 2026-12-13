use crate::business::{ports::retur_form::Repository,use_cases::retur_form::Baca};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,use_case:&Baca<R>)->Response{
 crate::presentation::controllers::retur_form::baca(request,use_case).await
}

pub async fn baca_keluar<R:Repository>(request:Request,use_case:&Baca<R>)->Response{
 crate::presentation::controllers::retur_form::baca_keluar(request,use_case).await
}
