use serde_json::Value;
pub(crate) fn scope(t:&Value)->bool{
 let rule:Value=serde_json::from_str(t["aturan_snapshot"].as_str().unwrap_or("")).unwrap_or(Value::Null);
 crate::business::models::partai_append::scope(t) && t["timbang2_kg"].is_null() && rule["arah"]=="MASUK" && rule["kode"]==t["jenis_kode"]
}
pub(crate) fn valid(p:&Value)->bool{
 let id=p["id"].as_i64().filter(|i|*i>0&&*i<=i32::MAX.into());
 p["action"]=="add_finish" && p["queued"]==true && id.is_some() && p["path"]==format!("/timbangan/partai/{}",id.unwrap_or(0)) && scope(&p["snapshot"]["ticket"]) && p["snapshot"]["ticket"]["id"]==p["id"] && p["step"]["kunci_baris"]==format!("{}#0",p["key"].as_str().unwrap_or("")) && p["step"]["petugas_id"]==p["actor"] && p["append_audit"]["aksi"]=="TAMBAH_PENIMBANGAN" && p["append_audit"]["akun_id"]==p["actor"] && p["audit"]["aksi"]=="SELESAI_PARTAI" && p["audit"]["akun_id"]==p["actor"] && p["updates"]["status_tiket"]=="SELESAI" && p["updates"]["timbang2_kg"].is_null() && p["updates"]["timbang2_petugas_id"]==p["actor"] && p["snapshot"]["cargo"].as_array().is_some_and(|a|a.len()==1) && p["cargo"].as_array().is_some_and(|a|a.len()==1) && p["snapshot"]["steps"].as_array().is_some_and(|a|!a.is_empty())
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;#[test]fn finish_requires_open_regular_frozen_partai(){let t=json!({"arah":"MASUK","jenis_kode":"GABAH_BASAH","cara_timbang":"PARTAI","jasa":false,"supplier_id":1,"status_tiket":"TERBUKA","status_transaksi":"AKTIF","terkunci":false,"aturan_snapshot":"{\"arah\":\"MASUK\",\"kode\":\"GABAH_BASAH\"}"});assert!(scope(&t));for(k,v)in[("cara_timbang",json!("DUA_KALI")),("arah",json!("KELUAR")),("jasa",json!(true)),("status_tiket",json!("SELESAI")),("terkunci",json!(true)),("purchase_batch_id",json!(1)),("timbang2_kg",json!(10)),("aturan_snapshot",json!("{}"))]{let mut x=t.clone();x[k]=v;assert!(!scope(&x));}}}
