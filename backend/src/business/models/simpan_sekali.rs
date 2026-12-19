use serde_json::Value;
pub(crate) fn valid(p:&Value)->bool{
 let t=&p["ticket"];let rule:Value=serde_json::from_str(t["aturan_snapshot"].as_str().unwrap_or("")).unwrap_or(Value::Null);
 p["action"]=="once"&&((p["queued"]==true&&p["plain_bebas"]!=true)||(p["queued"]==false&&p["plain_bebas"]==true&&p["plain"]!=true&&p["plain_external"]!=true))&&p["path"]=="/timbangan/timbang/BEBAS"&&t["kunci_kiriman"]==p["key"]&&t["arah"]=="BEBAS"&&t["jenis_kode"]=="BEBAS"&&t["cara_timbang"]=="SEKALI"&&t["status_tiket"]=="SELESAI"&&t["status_transaksi"]=="AKTIF"&&t["jasa"]==false&&t["pelanggan_id"].as_i64().is_some_and(|i|i>0&&i<=i32::MAX.into())&&["supplier_id","jasa_id","pengiriman_pk_id","pengiriman_snapshot","lintasan_transfer","purchase_batch_id","pk_purchase_batch_id","pihak_nama","timbang2_kg","timbang2_waktu"].iter().all(|k|t[*k].is_null())&&super::first_driver::valid(p)&&super::first_vehicle::valid(p,true)&&rule["kode"]=="BEBAS"&&rule["arah"]=="BEBAS"&&rule["sumber_tara"]=="MANUAL"&&rule["acuan"]=="TIDAK_ADA"&&rule["ambang_jenis"]=="TIDAK_ADA"&&p["cargo"].as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]=="BEBAS"&&["tara_standar_id","kualitas_id","merek_produk_id","packaging_material_id","package_size_id","nomor_acuan"].iter().all(|k|a[0][*k].is_null()))
}
#[cfg(test)]mod tests{
 use super::*;use serde_json::json;
 #[test]fn once_is_a_distinct_insert_scope(){
  let p=json!({"action":"once","queued":true,"path":"/timbangan/timbang/BEBAS","key":"k","ticket":{"kunci_kiriman":"k","arah":"BEBAS","jenis_kode":"BEBAS","cara_timbang":"SEKALI","status_tiket":"SELESAI","status_transaksi":"AKTIF","jasa":false,"pelanggan_id":1,"nama_sopir":"Sopir sintetis","aturan_snapshot":"{\"kode\":\"BEBAS\",\"arah\":\"BEBAS\",\"sumber_tara\":\"MANUAL\",\"acuan\":\"TIDAK_ADA\",\"ambang_jenis\":\"TIDAK_ADA\"}"},"driver":{"nama":"Sopir sintetis"},"cargo":[{"jenis_kode":"BEBAS"}]});assert!(valid(&p));
 let mut html=p.clone();html["queued"]=json!(false);html["plain_bebas"]=json!(true);assert!(valid(&html));
 for (key,value) in [("queued",json!(true)),("plain",json!(true)),("plain_external",json!(true))]{let mut invalid=html.clone();invalid[key]=value;assert!(!valid(&invalid));}

  for(k,v)in[("cara_timbang",json!("DUA_KALI")),("jasa",json!(true)),("nomor_polisi",json!("W 123 UJ")),("jasa_id",json!(1)),("timbang2_kg",json!(20))]{let mut q=p.clone();q["ticket"][k]=v;assert!(!valid(&q));}
  let mut q=p;q["queued"]=json!(false);assert!(!valid(&q));
 }
 #[test]fn once_accepts_atomic_vehicle_and_driver_intents(){
  let p=json!({"action":"once","queued":true,"path":"/timbangan/timbang/BEBAS","key":"k","ticket":{"kunci_kiriman":"k","arah":"BEBAS","jenis_kode":"BEBAS","cara_timbang":"SEKALI","status_tiket":"SELESAI","status_transaksi":"AKTIF","jasa":false,"pelanggan_id":1,"nama_sopir":"Sopir baru","nomor_polisi":"W 123 UJ","aturan_snapshot":"{\"kode\":\"BEBAS\",\"arah\":\"BEBAS\",\"sumber_tara\":\"MANUAL\",\"acuan\":\"TIDAK_ADA\",\"ambang_jenis\":\"TIDAK_ADA\"}"},"driver_resolution":{"mode":"new","name":"Sopir baru","key":"sopir baru"},"driver_aliases":[],"new_vehicle":{"nomor_polisi":"W 123 UJ"},"cargo":[{"jenis_kode":"BEBAS"}]});assert!(valid(&p));let mut q=p.clone();q["ticket"]["kendaraan_id"]=json!(1);assert!(!valid(&q));let mut q=p;q["ticket"]["status_tiket"]=json!("TERBUKA");assert!(!valid(&q));
 }
 #[test]fn once_confirmed_alias_keeps_target_binding(){
  let p=json!({"ticket":{"nama_sopir":"Sopir utama"},"driver":{"id":1,"nama":"Sopir utama","kunci_nama":"sopir utama"},"driver_resolution":{"mode":"alias","name":"Alias","key":"alias"},"driver_aliases":[{"kunci_nama":"alias","sopir_id":1}]});assert!(super::super::first_driver::valid(&p));let mut q=p;q["driver_aliases"][0]["sopir_id"]=json!(2);assert!(!super::super::first_driver::valid(&q));
 }

}
