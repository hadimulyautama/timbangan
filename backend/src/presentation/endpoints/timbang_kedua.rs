use crate::business::{ports::timbang_kedua::Repository,use_cases::timbang_kedua::Form};
use laravel::prelude::*;
pub async fn read<R:Repository>(request:Request,uc:&Form<R>)->Response{crate::presentation::controllers::timbang_kedua::read(request,uc).await}
