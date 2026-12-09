use crate::business::models::rekap::*;
pub trait Repository {
    fn baca(&self, p: Periode) -> impl std::future::Future<Output=Result<Ringkasan,Gagal>> + Send;
}
