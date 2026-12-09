use crate::business::{ports::rekap::Repository,use_cases::rekap::Rekap};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,uc:&Rekap<R>)->Response{crate::presentation::controllers::rekap::baca(request,uc).await}
