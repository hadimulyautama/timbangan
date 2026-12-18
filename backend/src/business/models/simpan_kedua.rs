use serde_json::Value;
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) enum Operation { Finish, Draft }
impl Operation {
    // Missing action is exactly the #67 finish-only wire contract.
    pub(crate) fn parse(plan:&Value)->Option<Self>{
        let action=match plan.get("action") { None=>"selesai",Some(v)=>v.as_str()? };
        match action {
            "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(Self::Finish),
            "sementara" if plan["queued"]==true && plan["updates"]["status_tiket"]=="TERBUKA" && plan["inspection"]==false=>Some(Self::Draft),
            _=>None,
        }
    }
    pub(crate) fn flag(self)->&'static str {match self{Self::Finish=>"TERAFLOW_RUST_SIMPAN_KEDUA",Self::Draft=>"TERAFLOW_RUST_SIMPAN_SEMENTARA"}}
}
#[cfg(test)] mod tests {
 use super::*;use serde_json::json;
 #[test] fn legacy_finish_and_queued_draft_are_distinct(){
  assert_eq!(Operation::parse(&json!({"updates":{"status_tiket":"SELESAI"}})),Some(Operation::Finish));
  let p=json!({"action":"sementara","queued":true,"inspection":false,"updates":{"status_tiket":"TERBUKA"}});
  assert_eq!(Operation::parse(&p),Some(Operation::Draft));
  for (key,value)in [("queued",json!(false)),("inspection",json!(true)),("action",json!("lain"))]{let mut q=p.clone();q[key]=value;assert_eq!(Operation::parse(&q),None);}
  assert_eq!(Operation::parse(&json!({"action":"sementara","queued":true,"inspection":false,"updates":{"status_tiket":"SELESAI"}})),None);
 }
}
