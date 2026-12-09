use crate::business::models::detail::*;
pub trait Repository {
    fn baca(&self, id: i32) -> impl std::future::Future<Output = Result<Rincian, Gagal>> + Send;
}
