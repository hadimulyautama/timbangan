use crate::business::models::akun::*;
pub fn sajikan(id:i32, role:&str, p:Profil)->Result<Jawaban,Gagal>{
 let label=match role {"PETUGAS"=>"Petugas Timbang","ADMIN"=>"Admin","SUPERADMIN"=>"Super Admin",_=>return Err(Gagal::Akses)};
 if id<=0{return Err(Gagal::Akses)}
 Ok(Jawaban{akun:id.to_string(),nama:p.nama,username:p.username,role:role.into(),peran:label.into(),tertaut:p.tertaut,profil_bisa_diubah:!p.tertaut,perangkat_kode:p.perangkat_kode,terakhir_login:p.terakhir_login})
}
