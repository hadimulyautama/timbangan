use crate::business::{ports::akun::Repository,use_cases::akun::Baca};
use laravel::prelude::*;
pub async fn baca<R:Repository>(request:Request,uc:&Baca<R>)->Response{crate::presentation::controllers::akun::baca(request,uc).await}
