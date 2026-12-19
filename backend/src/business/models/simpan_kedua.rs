use serde_json::Value;
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) enum Operation { Finish, Draft, DraftPlain, DraftPlainExternal, DraftJasa, FinishJasa, DraftBebas, FinishBebas, DraftTransfer, FinishTransfer, DraftReturn, FinishReturn, DraftSupplierReturn, FinishSupplierReturn }
impl Operation {
    // Missing action is exactly the #67 finish-only wire contract.
    pub(crate) fn parse(plan:&Value)->Option<Self>{
        let action=match plan.get("action") { None=>"selesai",Some(v)=>v.as_str()? };
        if plan["plain"]==true {
            if plan["queued"]!=false||plan["jasa"]==true||plan["bebas"]==true||plan["transfer"]==true||plan["retur"]==true||plan["retur_keluar"]==true{return None}
            return if action=="sementara"&&plan["updates"]["status_tiket"]=="TERBUKA"&&plan["inspection"]==false{Some(if plan["plain_external"]==true{Self::DraftPlainExternal}else{Self::DraftPlain})}else{None}
        }
        if plan["retur_keluar"]==true {
            if plan["jasa"]==true||plan["bebas"]==true||plan["transfer"]==true||plan["retur"]==true||plan["queued"]!=true{return None}
            return match action{
                "sementara" if plan["updates"]["status_tiket"]=="TERBUKA"&&plan["inspection"]==false=>Some(Self::DraftSupplierReturn),
                "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(Self::FinishSupplierReturn),
                _=>None,
            }
        }
        if plan["retur"]==true {
            if plan["jasa"]==true||plan["bebas"]==true||plan["transfer"]==true||plan["queued"]!=true{return None}
            return match action{
                "sementara" if plan["updates"]["status_tiket"]=="TERBUKA"&&plan["inspection"]==false=>Some(Self::DraftReturn),
                "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(Self::FinishReturn),
                _=>None,
            }
        }
        if plan["transfer"]==true {
            if plan["jasa"]==true||plan["bebas"]==true||plan["queued"]!=true||plan["inspection"]!=false{return None}
            return match action{
                "sementara" if plan["updates"]["status_tiket"]=="TERBUKA"=>Some(Self::DraftTransfer),
                "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(Self::FinishTransfer),
                _=>None,
            }
        }
        if plan["bebas"]==true {
            if plan["jasa"]==true || plan["queued"]!=true || plan["inspection"]!=false{return None}
            return match action {
                "sementara" if plan["updates"]["status_tiket"]=="TERBUKA"=>Some(Self::DraftBebas),
                "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(Self::FinishBebas),
                _=>None,
            }
        }
        match action {
            "selesai" if plan["updates"]["status_tiket"]=="SELESAI" && (plan["jasa"]!=true || plan["queued"]==true)=>Some(if plan["jasa"]==true{Self::FinishJasa}else{Self::Finish}),
            "sementara" if plan["queued"]==true && plan["updates"]["status_tiket"]=="TERBUKA" && plan["inspection"]==false=>Some(if plan["jasa"]==true{Self::DraftJasa}else{Self::Draft}),
            _=>None,
        }
    }
    pub(crate) fn flag(self)->&'static str {match self{Self::DraftPlainExternal=>"TERAFLOW_RUST_PLAIN_EXTERNAL_INCOMING",Self::DraftPlain=>"TERAFLOW_RUST_PLAIN_INCOMING",Self::DraftSupplierReturn|Self::FinishSupplierReturn=>"TERAFLOW_RUST_RETUR_KELUAR",Self::DraftReturn|Self::FinishReturn=>"TERAFLOW_RUST_RETUR_MASUK",Self::Finish=>"TERAFLOW_RUST_SIMPAN_KEDUA",Self::Draft=>"TERAFLOW_RUST_SIMPAN_SEMENTARA",Self::DraftJasa=>"TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA",Self::FinishJasa=>"TERAFLOW_RUST_SIMPAN_KEDUA_JASA",Self::DraftBebas=>"TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS",Self::FinishBebas=>"TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS",Self::DraftTransfer|Self::FinishTransfer=>"TERAFLOW_RUST_TRANSFER_SIMPAN"}}
}
#[cfg(test)] mod tests {
 use super::*;use serde_json::json;
 #[test] fn legacy_finish_and_queued_draft_are_distinct(){
  assert_eq!(Operation::parse(&json!({"updates":{"status_tiket":"SELESAI"}})),Some(Operation::Finish));
  let p=json!({"action":"sementara","queued":true,"inspection":false,"updates":{"status_tiket":"TERBUKA"}});
  assert_eq!(Operation::parse(&p),Some(Operation::Draft));
  let mut jasa=p.clone();jasa["jasa"]=json!(true);assert_eq!(Operation::parse(&jasa),Some(Operation::DraftJasa));
  assert_eq!(Operation::parse(&json!({"jasa":true,"updates":{"status_tiket":"SELESAI"}})),None);
  assert_eq!(Operation::parse(&json!({"action":"selesai","jasa":true,"queued":true,"updates":{"status_tiket":"SELESAI"}})),Some(Operation::FinishJasa));
  let mut bebas=p.clone();bebas["bebas"]=json!(true);assert_eq!(Operation::parse(&bebas),Some(Operation::DraftBebas));
  bebas["action"]=json!("selesai");assert_eq!(Operation::parse(&bebas),None);
  bebas["updates"]["status_tiket"]=json!("SELESAI");assert_eq!(Operation::parse(&bebas),Some(Operation::FinishBebas));
  for (key,value)in [("queued",json!(false)),("inspection",json!(true)),("jasa",json!(true))]{let mut q=bebas.clone();q[key]=value;assert_eq!(Operation::parse(&q),None);}
  for (key,value)in [("queued",json!(false)),("inspection",json!(true)),("action",json!("lain"))]{let mut q=p.clone();q[key]=value;assert_eq!(Operation::parse(&q),None);}
  assert_eq!(Operation::parse(&json!({"action":"sementara","queued":true,"inspection":false,"updates":{"status_tiket":"SELESAI"}})),None);
 }
}

#[cfg(test)]mod transfer_tests{use super::*;use serde_json::json;#[test]fn transfer_is_queued_and_independent(){let p=json!({"transfer":true,"queued":true,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});assert_eq!(Operation::parse(&p),Some(Operation::DraftTransfer));let mut f=p.clone();f["action"]=json!("selesai");f["updates"]["status_tiket"]=json!("SELESAI");assert_eq!(Operation::parse(&f),Some(Operation::FinishTransfer));for(k,v)in[("queued",json!(false)),("jasa",json!(true)),("bebas",json!(true)),("inspection",json!(true))]{let mut q=p.clone();q[k]=v;assert_eq!(Operation::parse(&q),None);}}}

#[cfg(test)]mod return_tests{use super::*;use serde_json::json;#[test]fn only_queued_return_draft_or_finish_can_inspect(){let p=json!({"retur":true,"queued":true,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});assert_eq!(Operation::parse(&p),Some(Operation::DraftReturn));let mut f=p.clone();f["action"]=json!("selesai");f["updates"]["status_tiket"]=json!("SELESAI");f["inspection"]=json!(true);assert_eq!(Operation::parse(&f),Some(Operation::FinishReturn));for(k,v)in[("queued",json!(false)),("jasa",json!(true)),("transfer",json!(true)),("bebas",json!(true))]{let mut q=f.clone();q[k]=v;assert_eq!(Operation::parse(&q),None);}}}

#[cfg(test)]mod supplier_return_tests{use super::*;use serde_json::json;#[test]fn supplier_return_is_separate_from_customer_return(){let p=json!({"retur_keluar":true,"queued":true,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});assert_eq!(Operation::parse(&p),Some(Operation::DraftSupplierReturn));let mut f=p.clone();f["action"]=json!("selesai");f["updates"]["status_tiket"]=json!("SELESAI");f["inspection"]=json!(true);assert_eq!(Operation::parse(&f),Some(Operation::FinishSupplierReturn));for(k,v)in[("retur",json!(true)),("queued",json!(false)),("jasa",json!(true)),("transfer",json!(true)),("bebas",json!(true))]{let mut q=f.clone();q[k]=v;assert_eq!(Operation::parse(&q),None);}}}

#[cfg(test)]mod plain_tests{use super::*;use serde_json::json;#[test]fn plain_draft_is_explicit_and_regular_only(){let p=json!({"plain":true,"queued":false,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});assert_eq!(Operation::parse(&p),Some(Operation::DraftPlain));for(k,v)in[("queued",json!(true)),("jasa",json!(true)),("bebas",json!(true)),("transfer",json!(true)),("retur",json!(true)),("retur_keluar",json!(true)),("inspection",json!(true)),("action",json!("selesai"))]{let mut q=p.clone();q[k]=v;assert_eq!(Operation::parse(&q),None);}}}

#[cfg(test)]mod external_plain_tests{use super::*;use serde_json::json;#[test]fn external_draft_is_explicit_and_separate(){let p=json!({"plain":true,"plain_external":true,"queued":false,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});assert_eq!(Operation::parse(&p),Some(Operation::DraftPlainExternal));let mut q=p.clone();q["queued"]=json!(true);assert_eq!(Operation::parse(&q),None);q=p;q["action"]=json!("selesai");assert_eq!(Operation::parse(&q),None);}}
