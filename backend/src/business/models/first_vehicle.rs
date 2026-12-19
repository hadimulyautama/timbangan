use serde_json::Value;
pub(crate) fn new_vehicle(p:&Value)->bool{p.get("new_vehicle").is_some()}
fn plate(s:&str)->bool{
 let a:Vec<_>=s.split(' ').collect();s.len()<=20&&a.len()==3&&!a.iter().any(|s|s.is_empty())&&a[0].bytes().all(|c|c.is_ascii_uppercase())&&a[1].bytes().all(|c|c.is_ascii_digit())&&a[2].bytes().all(|c|c.is_ascii_uppercase())
}
pub(crate) fn valid(p:&Value,optional:bool)->bool{
 let t=&p["ticket"];
 if new_vehicle(p){
  return p["new_vehicle"].as_object().is_some_and(|m|m.len()==1)&&p["new_vehicle"]["nomor_polisi"].as_str().is_some_and(plate)&&p["vehicle"].is_null()&&t["kendaraan_id"].is_null()&&t["nomor_polisi"]==p["new_vehicle"]["nomor_polisi"];
 }
 if t["kendaraan_id"].is_null(){return optional&&p["vehicle"].is_null()&&t["nomor_polisi"].is_null()}
 t["kendaraan_id"].as_i64().is_some_and(|i|i>0&&i<=i32::MAX.into())&&t["kendaraan_id"]==p["vehicle"]["id"]&&t["nomor_polisi"]==p["vehicle"]["nomor_polisi"]
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;
 #[test]fn intent_contains_only_canonical_plate_and_no_preallocated_master(){let p=json!({"new_vehicle":{"nomor_polisi":"W 123 UJ"},"ticket":{"nomor_polisi":"W 123 UJ"}});assert!(valid(&p,false));for s in ["", "w 123 UJ","W123UJ","W  123 UJ","W 123 -","W 12345678901234567 UJ"]{let mut q=p.clone();q["new_vehicle"]["nomor_polisi"]=json!(s);q["ticket"]["nomor_polisi"]=json!(s);assert!(!valid(&q,false));}let mut q=p.clone();q["new_vehicle"]["id"]=json!(1);assert!(!valid(&q,false));let mut q=p;q["ticket"]["kendaraan_id"]=json!(1);assert!(!valid(&q,false));}
 #[test]fn stored_optional_and_missing_are_distinct(){let p=json!({"ticket":{"kendaraan_id":1,"nomor_polisi":"W 123 UJ"},"vehicle":{"id":1,"nomor_polisi":"W 123 UJ"}});assert!(valid(&p,false));let q=json!({"ticket":{}});assert!(valid(&q,true));assert!(!valid(&q,false));let mut q=p;q["new_vehicle"]=Value::Null;assert!(!valid(&q,false));}
}
