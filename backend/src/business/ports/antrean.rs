use super::super::models::antrean::*;
pub trait RepositoryTruk {
    fn halaman_truk(&self, filter: Filter) -> impl Future<Output = Result<HalamanTruk, Gagal>> + Send;
}
pub trait Repository {
    fn halaman(&self, filter: Filter) -> impl Future<Output = Result<Halaman, Gagal>> + Send;
}
