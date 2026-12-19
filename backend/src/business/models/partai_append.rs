use serde_json::Value;
pub(crate) fn scope(t:&Value)->bool{
 t["arah"]=="MASUK" && t["cara_timbang"]=="PARTAI" && t["jasa"]==false && t["pelanggan_id"].is_null() && t["supplier_id"].as_i64().is_some_and(|i|i>0) && t["status_tiket"]=="TERBUKA" && t["status_transaksi"]=="AKTIF" && t["terkunci"]==false && ["jasa_id","pengiriman_pk_id","pengiriman_snapshot","lintasan_transfer","purchase_batch_id","pk_purchase_batch_id"].iter().all(|k|t[*k].is_null())
}
pub(crate) fn valid(p:&Value)->bool{
 if p["metadata_only"]==true{return metadata_valid(p)}
 let id=p["id"].as_i64().filter(|i|*i>0&&*i<=i32::MAX.into());
 p["action"]=="append" && crate::business::models::partai_create::transport(p) && id.is_some() && p["path"]==format!("/timbangan/partai/{}",id.unwrap_or(0)) && scope(&p["snapshot"]["ticket"]) && p["snapshot"]["ticket"]["id"]==p["id"] && p["step"]["kunci_baris"]==format!("{}#0",p["key"].as_str().unwrap_or("")) && p["step"]["petugas_id"]==p["actor"] && p["audit"]["aksi"]=="TAMBAH_PENIMBANGAN" && p["audit"]["akun_id"]==p["actor"] && p["snapshot"]["cargo"].as_array().is_some_and(|a|a.len()==1) && p["snapshot"]["steps"].as_array().is_some_and(|a|!a.is_empty()) && crate::business::models::partai_append::batch_valid(p)
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;#[test]fn append_is_open_regular_partai_only(){let t=json!({"arah":"MASUK","cara_timbang":"PARTAI","jasa":false,"supplier_id":1,"status_tiket":"TERBUKA","status_transaksi":"AKTIF","terkunci":false});assert!(scope(&t));for(k,v)in[("cara_timbang",json!("DUA_KALI")),("arah",json!("KELUAR")),("jasa",json!(true)),("status_tiket",json!("SELESAI")),("terkunci",json!(true)),("purchase_batch_id",json!(1))]{let mut x=t.clone();x[k]=v;assert!(!scope(&x));}}}

pub(crate) fn batch_valid(p:&Value)->bool{
 let Some(extra)=p.get("extra_steps")else{return p.get("batch").is_none()};
 let n=p["snapshot"]["steps"].as_array().map(|a|a.len()).unwrap_or(0);
 p["batch"]==true && p["step"]["urutan"]==n+1 && extra.as_array().is_some_and(|a|!a.is_empty()&&a.iter().enumerate().all(|(i,s)|s["urutan"]==n+i+2&&s["petugas_id"]==p["actor"]&&s["kunci_baris"]==format!("{}#{}",p["key"].as_str().unwrap_or(""),i+1)))
}
#[cfg(test)]mod batch_tests{use super::*;use serde_json::json;#[test]fn grouped_rows_require_stable_order_actor_and_intent(){let mut p=json!({"batch":true,"key":"k","actor":101,"snapshot":{"steps":[{},{}]},"step":{"urutan":3},"extra_steps":[{"urutan":4,"petugas_id":101,"kunci_baris":"k#1"},{"urutan":5,"petugas_id":101,"kunci_baris":"k#2"}]});assert!(batch_valid(&p));p["extra_steps"][1]["kunci_baris"]=json!("k#1");assert!(!batch_valid(&p));p["extra_steps"]=json!([]);assert!(!batch_valid(&p));assert!(batch_valid(&json!({})));assert!(!batch_valid(&json!({"batch":true})));}}

pub(crate) fn metadata_valid(p:&Value)->bool{
 let id=p["id"].as_i64().filter(|i|*i>0&&*i<=i32::MAX.into());
 p["action"]=="append"&&p["queued"]==false&&p["plain_partai"]==true&&crate::business::models::partai_create::transport(p)&&id.is_some()&&p["path"]==format!("/timbangan/partai/{}",id.unwrap_or(0))&&scope(&p["snapshot"]["ticket"])&&p["snapshot"]["ticket"]["id"]==p["id"]&&p["snapshot"]["cargo"].as_array().is_some_and(|a|a.len()==1)&&p["snapshot"]["steps"].as_array().is_some_and(|a|!a.is_empty())&&["step","extra_steps","batch","audit","process","total"].iter().all(|k|p[*k].is_null())&&(p["cargo"].is_null()||p["cargo"].as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]==p["snapshot"]["ticket"]["jenis_kode"]))
}
#[cfg(test)]mod metadata_tests{use super::*;use serde_json::json;#[test]fn metadata_only_is_plain_and_never_invents_a_weight_or_audit(){let p=json!({"action":"append","queued":false,"plain_partai":true,"metadata_only":true,"id":1,"path":"/timbangan/partai/1","snapshot":{"ticket":{"id":1,"arah":"MASUK","cara_timbang":"PARTAI","jenis_kode":"GABAH_KERING","jasa":false,"supplier_id":1,"status_tiket":"TERBUKA","status_transaksi":"AKTIF","terkunci":false},"cargo":[{}],"steps":[{}]}});assert!(valid(&p));for(k,v)in[("queued",json!(true)),("step",json!({})),("audit",json!({})),("total",json!("0.000")),("process",json!({}))]{let mut q=p.clone();q[k]=v;assert!(!valid(&q));}}}
