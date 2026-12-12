use crate::business::models::akun::*;
pub trait Repository { fn baca(&self,id:i32)->impl std::future::Future<Output=Result<Option<Profil>,Gagal>>+Send; }
