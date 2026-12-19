use serde_json::Value;
pub(crate) fn scope(t:&Value)->bool{
 t["arah"]=="MASUK" && t["cara_timbang"]=="PARTAI" && t["jasa"]==false && t["pelanggan_id"].is_null() && t["supplier_id"].as_i64().is_some_and(|i|i>0) && t["status_tiket"]=="TERBUKA" && t["status_transaksi"]=="AKTIF" && t["terkunci"]==false && ["jasa_id","pengiriman_pk_id","pengiriman_snapshot","lintasan_transfer","purchase_batch_id","pk_purchase_batch_id"].iter().all(|k|t[*k].is_null())
}
pub(crate) fn valid(p:&Value)->bool{
 let id=p["id"].as_i64().filter(|i|*i>0&&*i<=i32::MAX.into());
 p["action"]=="append" && p["queued"]==true && id.is_some() && p["path"]==format!("/timbangan/partai/{}",id.unwrap_or(0)) && scope(&p["snapshot"]["ticket"]) && p["snapshot"]["ticket"]["id"]==p["id"] && p["step"]["kunci_baris"]==format!("{}#0",p["key"].as_str().unwrap_or("")) && p["step"]["petugas_id"]==p["actor"] && p["audit"]["aksi"]=="TAMBAH_PENIMBANGAN" && p["audit"]["akun_id"]==p["actor"] && p["snapshot"]["cargo"].as_array().is_some_and(|a|a.len()==1) && p["snapshot"]["steps"].as_array().is_some_and(|a|!a.is_empty())
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;#[test]fn append_is_open_regular_partai_only(){let t=json!({"arah":"MASUK","cara_timbang":"PARTAI","jasa":false,"supplier_id":1,"status_tiket":"TERBUKA","status_transaksi":"AKTIF","terkunci":false});assert!(scope(&t));for(k,v)in[("cara_timbang",json!("DUA_KALI")),("arah",json!("KELUAR")),("jasa",json!(true)),("status_tiket",json!("SELESAI")),("terkunci",json!(true)),("purchase_batch_id",json!(1))]{let mut x=t.clone();x[k]=v;assert!(!scope(&x));}}}
