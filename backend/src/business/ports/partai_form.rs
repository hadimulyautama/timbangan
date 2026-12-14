use crate::business::models::partai_form::*;
pub trait Repository{fn baca(&self,p:Parameter,ruang:RuangTerverifikasi)->impl Future<Output=Result<DataMentah,Gagal>>+Send;}
