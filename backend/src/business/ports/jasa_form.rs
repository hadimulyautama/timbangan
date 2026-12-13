use crate::business::models::jasa_form::*;
pub trait Repository {
 fn baca(&self,parameter:Parameter,ruang:RuangTerverifikasi)->impl Future<Output=Result<DataMentah,Gagal>>+Send;
}
