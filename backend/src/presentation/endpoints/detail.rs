use crate::business::{ports::detail::Repository, use_cases::detail::Detail};
use laravel::prelude::*;
pub async fn baca<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    crate::presentation::controllers::detail::baca(request, use_case).await
}

pub async fn baca_v2<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    crate::presentation::controllers::detail::baca_v2(request, use_case).await
}

pub async fn baca_v3<R: Repository>(request: Request, use_case: &Detail<R>) -> Response {
    crate::presentation::controllers::detail::baca_v3(request, use_case).await
}

pub async fn baca_pengiriman<R:Repository>(request:Request,use_case:&Detail<R>)->Response{
    crate::presentation::controllers::detail::baca_pengiriman(request,use_case).await
}

pub async fn baca_transfer<R:crate::business::ports::detail::TransferRepository>(request:Request,uc:&crate::business::use_cases::detail::DetailTransfer<R>)->Response{
 crate::presentation::controllers::detail::baca_transfer(request,uc).await
}

pub async fn baca_linked<R:crate::business::ports::detail::LinkedRepository>(request:Request,uc:&crate::business::use_cases::detail::DetailTertaut<R>)->Response{crate::presentation::controllers::detail::baca_linked(request,uc).await}
