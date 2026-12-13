//! Domain formatting remains the canonical server implementation during UI migration.
use crate::business::models::pengiriman_form::*;
pub fn parameter(p:&Parameter)->Result<(),Gagal>{
 if p.actor.id<=0 || p.actor.token_version<=0 || !["PETUGAS","ADMIN","SUPERADMIN"].contains(&p.actor.role.as_str()){return Err(Gagal::Akses)}
 let format=time::format_description::parse("[year]-[month]-[day]").map_err(|_|Gagal::Parameter)?;
 if p.batas_hari.len()!=10 || time::Date::parse(&p.batas_hari,&format).is_err() || p.batas_hari.starts_with("0001-") || p.batas_hari.starts_with("9999-") {return Err(Gagal::Parameter)}
 // Native supplies this signed read-only preview prefix. SQL LIKE keeps its
 // canonical wildcard semantics; no number is reserved or allocated here.
 if !p.kode_prefix.starts_with("KLR-") || !p.kode_prefix.ends_with('-') || p.kode_prefix.len()>64 {return Err(Gagal::Parameter)}
 Ok(())
}
pub fn projection(data:DataMentah)->Result<DataMentah,Gagal>{
 if data.contract!=1 {return Err(Gagal::TidakDidukung)}
 let Some(rule)=data.jenis.as_ref().and_then(|v|v.as_object())else{return Err(Gagal::TidakDidukung)};
 if rule.get("kode").and_then(|v|v.as_str())!=Some("PENGIRIMAN") || rule.get("arah").and_then(|v|v.as_str())!=Some("KELUAR") {return Err(Gagal::TidakDidukung)}
 if data.kendaraan_sejarah.len()>200 {return Err(Gagal::TidakDidukung)}
 Ok(data)
}
