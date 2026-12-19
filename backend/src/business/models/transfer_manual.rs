use serde_json::Value;
fn id(v:&Value)->bool{v.as_i64().is_some_and(|i|i>0&&i<=i32::MAX.into())}
pub(crate) fn route(v:&Value)->bool{
 if v["versi"]!=1||v.as_object().is_none_or(|o|o.len()!=3)||v["asal"].as_object().is_none_or(|o|o.len()!=2)||v["tujuan"].as_object().is_none_or(|o|o.len()!=4){return false}
 let a=&v["asal"];let b=&v["tujuan"];id(&a["gudang_id"])&&id(&b["gudang_id"])&&a["gudang_id"]!=b["gudang_id"]&&a["nama"].as_str().is_some_and(|s|!s.is_empty())&&b["nama"].as_str().is_some_and(|s|!s.is_empty())&&if b["silo_id"].is_null(){b["pilihan"]==format!("gudang:{}",b["gudang_id"])}else{id(&b["silo_id"])&&b["pilihan"]==format!("silo:{}",b["silo_id"])}
}
pub(crate) fn ticket(t:&Value)->bool{
 let rule:Value=serde_json::from_str(t["aturan_snapshot"].as_str().unwrap_or("")).unwrap_or(Value::Null);
 t["terkunci"]!=true&&t["arah"]=="TRANSFER"&&t["jenis_kode"]=="TRANSFER"&&t["cara_timbang"]=="DUA_KALI"&&t["jasa"]==false&&["supplier_id","pelanggan_id","jasa_id","pengiriman_pk_id","pengiriman_snapshot","purchase_batch_id","pk_purchase_batch_id"].iter().all(|k|t[*k].is_null())&&rule["kode"]=="TRANSFER"&&rule["arah"]=="TRANSFER"&&rule["acuan"]=="TIDAK_ADA"&&rule["sumber_tara"]=="MANUAL"&&rule["ambang_jenis"]=="TIDAK_ADA"&&route(&t["lintasan_transfer"])
}
pub(crate) fn first(p:&Value)->bool{
 let t=&p["ticket"];let v=&t["lintasan_transfer"];let label=format!("{} → {}",v["asal"]["nama"].as_str().unwrap_or(""),v["tujuan"]["nama"].as_str().unwrap_or("")).chars().take(100).collect::<String>();
 p["action"]=="first"&&((p["queued"]==true&&p["plain_mandiri"].is_null())||(p["queued"]==false&&p["plain_mandiri"]=="transfer"&&p["plain"]!=true&&p["plain_external"]!=true&&p["plain_bebas"]!=true))&&p["path"]=="/timbangan/timbang/TRANSFER"&&t["kunci_kiriman"]==p["key"]&&ticket(t)&&t["status_tiket"]=="TERBUKA"&&t["status_transaksi"]=="AKTIF"&&t["timbang2_kg"].is_null()&&t["pihak_nama"]==label&&super::first_driver::valid(p)&&super::first_vehicle::valid(p,true)&&p["supplier"].is_null()&&p["cargo"].as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]=="TRANSFER")&&p["audit"]["aksi"]=="SIMPAN_TIMBANG_1"&&p["audit"]["akun_id"]==p["actor"]
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;#[test]fn manual_route_rejects_pk_shape(){let v=json!({"versi":1,"asal":{"gudang_id":1,"nama":"G1"},"tujuan":{"gudang_id":2,"silo_id":null,"pilihan":"gudang:2","nama":"G2"}});assert!(route(&v));let mut silo=v.clone();silo["tujuan"]["silo_id"]=json!(3);silo["tujuan"]["pilihan"]=json!("silo:3");assert!(route(&silo));let mut bad=v;bad["_pengiriman_pk"]=json!({"id":1});assert!(!route(&bad));}}

#[cfg(test)]mod first_tests{use super::*;use serde_json::json;#[test]fn first_is_manual_and_can_omit_vehicle(){
 let route=json!({"versi":1,"asal":{"gudang_id":1,"nama":"G1"},"tujuan":{"gudang_id":2,"silo_id":null,"pilihan":"gudang:2","nama":"G2"}});
 let t=json!({"arah":"TRANSFER","jenis_kode":"TRANSFER","cara_timbang":"DUA_KALI","jasa":false,"status_tiket":"TERBUKA","status_transaksi":"AKTIF","kunci_kiriman":"k","nama_sopir":"Sopir sintetis","pihak_nama":"G1 → G2","aturan_snapshot":"{\"kode\":\"TRANSFER\",\"arah\":\"TRANSFER\",\"acuan\":\"TIDAK_ADA\",\"sumber_tara\":\"MANUAL\",\"ambang_jenis\":\"TIDAK_ADA\"}","lintasan_transfer":route});
 let p=json!({"action":"first","queued":true,"path":"/timbangan/timbang/TRANSFER","key":"k","actor":101,"ticket":t,"driver":{"nama":"Sopir sintetis"},"cargo":[{"jenis_kode":"TRANSFER"}],"audit":{"aksi":"SIMPAN_TIMBANG_1","akun_id":101}});assert!(first(&p));
 let mut html=p.clone();html["queued"]=json!(false);html["plain_mandiri"]=json!("transfer");assert!(first(&html));
 for(k,v)in[("queued",json!(true)),("plain_mandiri",json!("wrong")),("plain",json!(true)),("plain_bebas",json!(true))]{let mut q=html.clone();q[k]=v;assert!(!first(&q));}

 for(k,v)in[("pengiriman_pk_id",json!(1)),("pengiriman_snapshot",json!({})),("supplier_id",json!(1)),("pelanggan_id",json!(1)),("jasa",json!(true)),("terkunci",json!(true)),("arah",json!("KELUAR"))]{let mut q=p.clone();q["ticket"][k]=v;assert!(!first(&q));}
 let mut q=p;q["queued"]=json!(false);assert!(!first(&q));
}}

#[cfg(test)]mod identity_tests{use super::*;use serde_json::json;
 fn plan()->Value{let t=json!({"arah":"TRANSFER","jenis_kode":"TRANSFER","cara_timbang":"DUA_KALI","jasa":false,"status_tiket":"TERBUKA","status_transaksi":"AKTIF","kunci_kiriman":"k","nama_sopir":"Arif","nomor_polisi":"W 321 UJ","pihak_nama":"G1 → G2","aturan_snapshot":"{\"kode\":\"TRANSFER\",\"arah\":\"TRANSFER\",\"acuan\":\"TIDAK_ADA\",\"sumber_tara\":\"MANUAL\",\"ambang_jenis\":\"TIDAK_ADA\"}","lintasan_transfer":{"versi":1,"asal":{"gudang_id":1,"nama":"G1"},"tujuan":{"gudang_id":2,"silo_id":null,"pilihan":"gudang:2","nama":"G2"}}});json!({"action":"first","queued":true,"path":"/timbangan/timbang/TRANSFER","key":"k","actor":101,"ticket":t,"driver_resolution":{"mode":"new","name":"Arif","key":"arif"},"driver_aliases":[],"new_vehicle":{"nomor_polisi":"W 321 UJ"},"cargo":[{"jenis_kode":"TRANSFER"}],"audit":{"aksi":"SIMPAN_TIMBANG_1","akun_id":101}})}
 #[test]fn new_transfer_identities_never_allocate_client_master_ids(){let p=plan();assert!(first(&p));for field in ["kendaraan_id","pengiriman_pk_id","supplier_id"]{let mut q=p.clone();q["ticket"][field]=json!(1);assert!(!first(&q));}let mut q=p;q["driver_resolution"]["id"]=json!(2);assert!(!first(&q));}
 #[test]fn transfer_alias_is_confirmed_and_does_not_widen_route(){let mut p=plan();p["driver_resolution"]=json!({"mode":"alias","name":"Arif alias","key":"arif alias"});p["driver"]=json!({"id":7,"nama":"Arif","kunci_nama":"arif"});p["driver_aliases"]=json!([{"kunci_nama":"arif alias","sopir_id":7}]);assert!(first(&p));let mut q=p.clone();q["driver_aliases"][0]["sopir_id"]=json!(8);assert!(!first(&q));p["ticket"]["lintasan_transfer"]["_pengiriman_pk"]=json!({"id":1});assert!(!first(&p));}
}
