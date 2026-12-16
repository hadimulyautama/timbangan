use crate::business::models::timbang_kedua::*;
pub fn validate(p:&Pilihan,r:&RuangTerverifikasi)->Result<(),Gagal>{
 if p.actor.id<=0||p.actor.token_version<=0||!matches!(p.actor.role.as_str(),"PETUGAS"|"ADMIN"|"SUPERADMIN")||r.company_id<=0||r.ruang_id.is_empty(){return Err(Gagal::Akses)}
 if p.id<=0{return Err(Gagal::Pilihan)}
 Ok(())
}
