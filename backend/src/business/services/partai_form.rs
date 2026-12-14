use crate::business::models::partai_form::*;
pub fn parameter(p:&Parameter)->Result<(),Gagal>{
 if p.actor.id<=0||p.actor.token_version<=0||!["PETUGAS","ADMIN","SUPERADMIN"].contains(&p.actor.role.as_str()){return Err(Gagal::Akses)}
 if p.id<=0{return Err(Gagal::Parameter)}Ok(())
}
pub fn projection(d:DataMentah,id:i32)->Result<DataMentah,Gagal>{
 match (d.state.as_str(),d.ticket.as_ref()){
 ("missing"|"native",None)=>Ok(d),
 ("partai",Some(t)) if t.id==id && ["TERBUKA","SELESAI","DITUTUP_PAKSA"].contains(&t.status_tiket.as_str())=>Ok(d),
 _=>Err(Gagal::TidakDidukung)
 }
}
