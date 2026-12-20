use crate::business::models::detail::*;
pub trait Repository {
    fn baca(&self, id: i32) -> impl std::future::Future<Output = Result<Rincian, Gagal>> + Send;
}

pub trait TransferRepository {
 fn baca_transfer(&self,p:PilihanTransfer,room:crate::business::models::jasa_form::RuangTerverifikasi)->impl std::future::Future<Output=Result<Rincian,Gagal>>+Send;
}

pub trait LinkedRepository {
 fn baca_linked(&self,p:PilihanTertaut,room:crate::business::models::jasa_form::RuangTerverifikasi)->impl std::future::Future<Output=Result<Rincian,Gagal>>+Send;
}
