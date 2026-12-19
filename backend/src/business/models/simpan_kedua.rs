use serde_json::Value;
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) enum Operation { Finish, Draft, DraftJasa }
impl Operation {
    // Missing action is exactly the #67 finish-only wire contract.
    pub(crate) fn parse(plan:&Value)->Option<Self>{
        let action=match plan.get("action") { None=>"selesai",Some(v)=>v.as_str()? };
        match action {
            "selesai" if plan["jasa"]!=true && plan["updates"]["status_tiket"]=="SELESAI"=>Some(Self::Finish),
            "sementara" if plan["queued"]==true && plan["updates"]["status_tiket"]=="TERBUKA" && plan["inspection"]==false=>Some(if plan["jasa"]==true{Self::DraftJasa}else{Self::Draft}),
            _=>None,
        }
    }
    pub(crate) fn flag(self)->&'static str {match self{Self::Finish=>"TERAFLOW_RUST_SIMPAN_KEDUA",Self::Draft=>"TERAFLOW_RUST_SIMPAN_SEMENTARA",Self::DraftJasa=>"TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA"}}
}
#[cfg(test)] mod tests {
 use super::*;use serde_json::json;
 #[test] fn legacy_finish_and_queued_draft_are_distinct(){
  assert_eq!(Operation::parse(&json!({"updates":{"status_tiket":"SELESAI"}})),Some(Operation::Finish));
  let p=json!({"action":"sementara","queued":true,"inspection":false,"updates":{"status_tiket":"TERBUKA"}});
  assert_eq!(Operation::parse(&p),Some(Operation::Draft));
  let mut jasa=p.clone();jasa["jasa"]=json!(true);assert_eq!(Operation::parse(&jasa),Some(Operation::DraftJasa));
  assert_eq!(Operation::parse(&json!({"jasa":true,"updates":{"status_tiket":"SELESAI"}})),None);
  for (key,value)in [("queued",json!(false)),("inspection",json!(true)),("action",json!("lain"))]{let mut q=p.clone();q[key]=value;assert_eq!(Operation::parse(&q),None);}
  assert_eq!(Operation::parse(&json!({"action":"sementara","queued":true,"inspection":false,"updates":{"status_tiket":"SELESAI"}})),None);
 }
}
