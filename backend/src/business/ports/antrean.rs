use super::super::models::antrean::*;
pub trait Repository {
    fn halaman(&self, filter: Filter) -> impl Future<Output = Result<Halaman, Gagal>> + Send;
}
