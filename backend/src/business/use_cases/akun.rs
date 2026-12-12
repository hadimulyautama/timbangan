use crate::business::{models::akun::*,ports::akun::Repository,services::akun::sajikan};
pub struct Baca<R>(pub R);
impl<R:Repository>Baca<R>{pub async fn jalan(&self,id:i32,role:&str)->Result<Jawaban,Gagal>{
 if id<=0||!["PETUGAS","ADMIN","SUPERADMIN"].contains(&role){return Err(Gagal::Akses)}
 let p=self.0.baca(id).await?.ok_or(Gagal::Akses)?;sajikan(id,role,p)
}}
#[cfg(test)]mod tests{use super::*;
 struct Never;impl Repository for Never{async fn baca(&self,_:i32)->Result<Option<Profil>,Gagal>{panic!("invalid identity reached DAO")}}
 #[tokio::test]async fn identity_and_role_before_read(){for(id,role)in[(0,"ADMIN"),(-1,"PETUGAS"),(1,"OTHER")]{assert!(matches!(Baca(Never).jalan(id,role).await,Err(Gagal::Akses)))}}
 struct Fake(bool);impl Repository for Fake{async fn baca(&self,id:i32)->Result<Option<Profil>,Gagal>{assert_eq!(id,7);Ok(Some(Profil{nama:"Synthetic".into(),username:"synthetic".into(),tertaut:self.0,perangkat_kode:None,terakhir_login:None}))}}
 #[tokio::test]async fn linked_profile_hint_and_whitelist(){for linked in[false,true]{let d=Baca(Fake(linked)).jalan(7,"PETUGAS").await.unwrap();assert_eq!(d.profil_bisa_diubah,!linked);assert_eq!(d.akun,"7");let v=serde_json::to_value(d).unwrap();assert_eq!(v.as_object().unwrap().len(),9);assert!(v.get("password_hash").is_none())}}
}
