use serde_json::Value;
pub(crate) fn extended(p:&Value)->bool{p.get("driver_resolution").is_some()}
fn text(v:&Value,max:usize)->bool{v.as_str().is_some_and(|s|!s.trim().is_empty()&&s.chars().count()<=max&&!s.contains('\0'))}
pub(crate) fn valid(p:&Value)->bool{
 let name=&p["ticket"]["nama_sopir"];if !text(name,100){return false}
 if !extended(p){return name==&p["driver"]["nama"]}
 let r=&p["driver_resolution"];let a=&p["driver_aliases"];
 if !r.as_object().is_some_and(|m|m.len()==3)||!text(&r["name"],100)||!text(&r["key"],200){return false}
 match r["mode"].as_str(){
 Some("new")=>p["driver"].is_null()&&name==&r["name"]&&a.as_array().is_some_and(|a|a.is_empty()),
 Some("stored")|Some("alias")=>p["driver"]["id"].as_i64().is_some_and(|i|i>0&&i<=i32::MAX.into())&&name==&p["driver"]["nama"]&&if r["mode"]=="stored"{a.as_array().is_some_and(|a|a.is_empty())&&p["driver"]["kunci_nama"]==r["key"]}else{a.as_array().is_some_and(|a|a.len()==1&&a[0]["kunci_nama"]==r["key"]&&a[0]["sopir_id"]==p["driver"]["id"])},
 _=>false
 }
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;
 #[test]fn new_identity_has_no_client_allocated_master(){let p=json!({"ticket":{"nama_sopir":"Arif"},"driver_resolution":{"mode":"new","name":"Arif","key":"arif"},"driver_aliases":[]});assert!(valid(&p));for field in ["id","unknown"]{let mut q=p.clone();q["driver_resolution"][field]=json!(1);assert!(!valid(&q));}let mut q=p;q["driver"]=json!({"id":1,"nama":"Arif"});assert!(!valid(&q));}
 #[test]fn only_confirmed_alias_selects_its_snapshot_target(){let p=json!({"ticket":{"nama_sopir":"Arif Utama"},"driver":{"id":1,"nama":"Arif Utama","kunci_nama":"arif utama"},"driver_resolution":{"mode":"alias","name":"Arif","key":"arif"},"driver_aliases":[{"kunci_nama":"arif","sopir_id":1}]});assert!(valid(&p));let mut q=p.clone();q["driver_aliases"][0]["sopir_id"]=json!(2);assert!(!valid(&q));let mut q=p;q["driver_aliases"]=json!([]);assert!(!valid(&q));}
 #[test]fn old_plan_shape_remains_valid(){assert!(valid(&json!({"ticket":{"nama_sopir":"Arif"},"driver":{"nama":"Arif"}})));assert!(!valid(&json!({"ticket":{"nama_sopir":"Arif"},"driver_resolution":null})));}
}
