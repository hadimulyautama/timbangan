use serde_json::Value;
pub(crate) fn external_kind(kind:&str)->bool{
 ["MENIR_MASUK","BEKATUL_MASUK","REJECT_MASUK"].contains(&kind) || kind.strip_prefix("HS_").and_then(|s|s.strip_suffix("_MASUK")).is_some_and(|s|s.len()==15&&s.bytes().all(|b|b.is_ascii_digit()||(b'A'..=b'F').contains(&b)))
}
pub(crate) fn transport(p:&Value)->bool{
 if p["queued"]==true{return p["plain_partai"].is_null()}
 let t=if p["action"]=="create"{&p["ticket"]}else{&p["snapshot"]["ticket"]};let kind=t["jenis_kode"].as_str().unwrap_or("");
 p["queued"]==false&&p["plain_partai"]==true&&["plain","plain_bebas","plain_external","jasa","transfer","bebas","retur","retur_keluar"].iter().all(|k|p[*k]!=true)&&p["plain_mandiri"].is_null()&&p["plain_return"].is_null()&&(["GABAH_BASAH","GABAH_KERING","BERAS_PK","BROKEN_MASUK","BERAS_MASUK"].contains(&kind)||external_kind(kind))
}
pub(crate) fn valid(p:&Value)->bool{
 let t=&p["ticket"];let kind=t["jenis_kode"].as_str().unwrap_or("");let rule:Value=serde_json::from_str(t["aturan_snapshot"].as_str().unwrap_or("")).unwrap_or(Value::Null);
 p["action"]=="create" && transport(p) && (["GABAH_BASAH","GABAH_KERING","BERAS_PK","BROKEN_MASUK","BERAS_MASUK"].contains(&kind)||external_kind(kind)) && p["path"]==format!("/timbangan/partai/{kind}/baru") && t["kunci_kiriman"]==p["key"] && t["arah"]=="MASUK" && t["jenis_kode"]==kind && t["cara_timbang"]=="PARTAI" && t["status_tiket"]=="TERBUKA" && t["status_transaksi"]=="AKTIF" && t["jasa"]==false && t["supplier_id"].as_i64().is_some_and(|i|i>0&&i<=i32::MAX.into()) && ["pelanggan_id","jasa_id","pengiriman_pk_id","pengiriman_snapshot","lintasan_transfer","purchase_batch_id","pk_purchase_batch_id","nomor_polisi","kendaraan_id","nama_sopir","pihak_nama","timbang2_kg","timbang2_waktu","timbang2_petugas_id"].iter().all(|k|t[*k].is_null()) && rule["kode"]==kind && rule["arah"]=="MASUK" && p["cargo"].as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]==kind) && p["step"]["urutan"]==1 && p["step"]["kunci_baris"].is_null() && p["step"]["petugas_id"]==p["actor"] && p["audit"]["aksi"]=="SIMPAN_TIMBANG_1" && multi_valid(p) && finish_valid(p)
}
fn multi_valid(p:&Value)->bool{
 match p.get("extra_steps"){
 None=>p.get("multi").is_none(),
 Some(rows)=>p["multi"]==true && rows.as_array().is_some_and(|a|!a.is_empty() && a.iter().enumerate().all(|(i,r)|r["urutan"]==i+2 && r["petugas_id"]==p["actor"] && r["kunci_baris"]==format!("{}#{i}",p["key"].as_str().unwrap_or("")))) && p["append_audit"]["aksi"]=="TAMBAH_PENIMBANGAN" && p["append_audit"]["akun_id"]==p["actor"] && p["total"].as_str().and_then(|s|s.parse::<f64>().ok()).is_some_and(|n|n.is_finite()&&n>=0.0)
 }
}
fn finish_valid(p:&Value)->bool{
 if p.get("finish").is_none(){return true}
 p["finish"]==true && p["final_updates"]["status_tiket"]=="SELESAI" && p["final_updates"]["timbang2_kg"].is_null() && p["final_updates"]["timbang2_petugas_id"]==p["actor"] && p["final_updates"]["timbang2_waktu"].is_string() && p["final_audit"]["aksi"]=="SELESAI_PARTAI" && p["final_audit"]["akun_id"]==p["actor"] && p["final_cargo"].as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]==p["ticket"]["jenis_kode"])
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;#[test]fn reject_nonqueued_and_other_actions(){assert!(!valid(&json!({"action":"finish","queued":true})));assert!(!valid(&json!({"action":"create","queued":false})));}}

#[cfg(test)]mod scope_tests{
 use super::*;use serde_json::json;
 #[test]fn create_requires_one_regular_open_ticket_and_first_row(){
  let p=json!({"action":"create","queued":true,"path":"/timbangan/partai/GABAH_BASAH/baru","key":"k","actor":101,"ticket":{"kunci_kiriman":"k","arah":"MASUK","jenis_kode":"GABAH_BASAH","cara_timbang":"PARTAI","status_tiket":"TERBUKA","status_transaksi":"AKTIF","jasa":false,"supplier_id":1,"aturan_snapshot":"{\"kode\":\"GABAH_BASAH\",\"arah\":\"MASUK\"}"},"cargo":[{"jenis_kode":"GABAH_BASAH"}],"step":{"urutan":1,"petugas_id":101},"audit":{"aksi":"SIMPAN_TIMBANG_1"}});assert!(valid(&p));
  for(k,v)in[("status_tiket",json!("SELESAI")),("arah",json!("KELUAR")),("cara_timbang",json!("SEKALI")),("jasa",json!(true)),("pelanggan_id",json!(1)),("pengiriman_pk_id",json!(1)),("purchase_batch_id",json!(1)),("timbang2_kg",json!(1))]{let mut q=p.clone();q["ticket"][k]=v;assert!(!valid(&q));}
  let mut q=p;q["step"]["urutan"]=json!(2);assert!(!valid(&q));
 }
}

#[cfg(test)]mod variant_tests{use super::*;use serde_json::json;#[test]fn supported_commodity_path_rule_cargo_must_agree(){
 for kind in ["GABAH_BASAH","GABAH_KERING","BERAS_PK","BROKEN_MASUK","BERAS_MASUK"]{
 let mut p=json!({"action":"create","queued":true,"key":"k","actor":101,"ticket":{"kunci_kiriman":"k","arah":"MASUK","cara_timbang":"PARTAI","status_tiket":"TERBUKA","status_transaksi":"AKTIF","jasa":false,"supplier_id":1},"step":{"urutan":1,"petugas_id":101},"audit":{"aksi":"SIMPAN_TIMBANG_1"}});
 p["path"]=json!(format!("/timbangan/partai/{kind}/baru"));p["ticket"]["jenis_kode"]=json!(kind);p["ticket"]["aturan_snapshot"]=json!(json!({"kode":kind,"arah":"MASUK"}).to_string());p["cargo"]=json!([{"jenis_kode":kind}]);assert!(valid(&p));p["path"]=json!("/timbangan/partai/TRANSFER/baru");assert!(!valid(&p));
 }
}}

#[cfg(test)]mod multi_tests{use super::*;use serde_json::json;#[test]fn multi_requires_ordered_rows_same_actor_and_intent(){let mut p=json!({"multi":true,"key":"k","actor":101,"extra_steps":[{"urutan":2,"petugas_id":101,"kunci_baris":"k#0"},{"urutan":3,"petugas_id":101,"kunci_baris":"k#1"}],"append_audit":{"aksi":"TAMBAH_PENIMBANGAN","akun_id":101},"total":"9.000"});assert!(multi_valid(&p));p["extra_steps"][1]["kunci_baris"]=json!("k#0");assert!(!multi_valid(&p));p["extra_steps"]=json!([]);assert!(!multi_valid(&p));assert!(!multi_valid(&json!({"multi":true})));assert!(multi_valid(&json!({})));}}

#[cfg(test)]mod finish_tests{use super::*;use serde_json::json;#[test]fn finish_requires_final_actor_status_audit_and_cargo(){let mut p=json!({"finish":true,"actor":101,"ticket":{"jenis_kode":"BERAS_PK"},"final_updates":{"status_tiket":"SELESAI","timbang2_petugas_id":101,"timbang2_waktu":"2026-12-19T01:00:00+07:00"},"final_audit":{"aksi":"SELESAI_PARTAI","akun_id":101},"final_cargo":[{"jenis_kode":"BERAS_PK"}]});assert!(finish_valid(&p));p["final_updates"]["timbang2_petugas_id"]=json!(102);assert!(!finish_valid(&p));assert!(!finish_valid(&json!({"finish":true})));assert!(finish_valid(&json!({})));}}

#[cfg(test)]mod external_tests{use super::*;#[test]fn external_kind_is_only_incoming_master_variants(){for k in ["MENIR_MASUK","BEKATUL_MASUK","REJECT_MASUK","HS_0123456789ABCDE_MASUK"]{assert!(external_kind(k))}for k in ["PENGIRIMAN","MENIR","HS_0123456789ABCDE","HS_0123456789ABCDE_KELUAR","HS_0123456789abcde_MASUK","HS_short_MASUK","HS_0123456789ABCDG_MASUK"]{assert!(!external_kind(k))}}}

#[cfg(test)]mod plain_tests{use super::*;use serde_json::json;
 #[test]fn transport_rejects_mixed_families_and_unknown_commodity(){for kind in["GABAH_BASAH","BERAS_MASUK","MENIR_MASUK","HS_0123456789ABCDE_MASUK"]{let p=json!({"action":"create","queued":false,"plain_partai":true,"ticket":{"jenis_kode":kind}});assert!(transport(&p));for(k,v)in[("queued",json!(true)),("plain_return",json!("return_incoming")),("plain_mandiri",json!("transfer")),("jasa",json!(true)),("plain",json!(true))]{let mut q=p.clone();q[k]=v;assert!(!transport(&q));}}assert!(!transport(&json!({"action":"create","queued":false,"plain_partai":true,"ticket":{"jenis_kode":"MENIR"}})));assert!(transport(&json!({"queued":true})));}
}
