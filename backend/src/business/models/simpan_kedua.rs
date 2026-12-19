use serde_json::Value;
#[derive(Clone,Copy,Debug,PartialEq)]
pub(crate) enum Operation { Finish, Draft, DraftPlainReturn, FinishPlainReturn, DraftPlainSupplierReturn, FinishPlainSupplierReturn, DraftPlainJasa, FinishPlainJasa, DraftPlainTransfer, FinishPlainTransfer, DraftPlainBebas, FinishPlainBebas, DraftPlain, DraftPlainExternal, DraftJasa, FinishJasa, DraftBebas, FinishBebas, DraftTransfer, FinishTransfer, DraftReturn, FinishReturn, DraftSupplierReturn, FinishSupplierReturn }
impl Operation {
    // Missing action is exactly the #67 finish-only wire contract.
    pub(crate) fn parse(plan:&Value)->Option<Self>{
        let action=match plan.get("action") { None=>"selesai",Some(v)=>v.as_str()? };
        if let Some(family)=plan["plain_return"].as_str(){
            if plan["queued"]!=false||plan["jasa"]==true||plan["transfer"]==true||plan["bebas"]==true||plan["plain"]==true||plan["plain_external"]==true||plan["plain_bebas"]==true||!plan["plain_mandiri"].is_null(){return None}
            let incoming=family=="return_incoming"&&plan["retur"]==true&&plan["retur_keluar"]!=true;
            let outgoing=family=="return_outgoing"&&plan["retur_keluar"]==true&&plan["retur"]!=true;
            if !incoming&&!outgoing{return None}
            return match action{
                "sementara" if plan["updates"]["status_tiket"]=="TERBUKA"&&plan["inspection"]==false=>Some(if incoming{Self::DraftPlainReturn}else{Self::DraftPlainSupplierReturn}),
                "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(if incoming{Self::FinishPlainReturn}else{Self::FinishPlainSupplierReturn}),
                _=>None,
            }
        }
        if let Some(family)=plan["plain_mandiri"].as_str(){
            if plan["queued"]!=false||plan["bebas"]==true||plan["retur"]==true||plan["retur_keluar"]==true||plan["plain"]==true||plan["plain_external"]==true||plan["plain_bebas"]==true{return None}
            let jasa=family=="jasa"&&plan["jasa"]==true&&plan["transfer"]!=true;
            let transfer=family=="transfer"&&plan["transfer"]==true&&plan["jasa"]!=true&&plan["inspection"]==false;
            if !jasa&&!transfer{return None}
            return match action{
                "sementara" if plan["updates"]["status_tiket"]=="TERBUKA"&&plan["inspection"]==false=>Some(if jasa{Self::DraftPlainJasa}else{Self::DraftPlainTransfer}),
                "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(if jasa{Self::FinishPlainJasa}else{Self::FinishPlainTransfer}),
                _=>None,
            }
        }
        if plan["plain_bebas"]==true {
            if plan["queued"]!=false||plan["bebas"]!=true||plan["jasa"]==true||plan["transfer"]==true||plan["retur"]==true||plan["retur_keluar"]==true||plan["plain"]==true||plan["plain_external"]==true||plan["inspection"]!=false{return None}
            return match action{
                "sementara" if plan["updates"]["status_tiket"]=="TERBUKA"=>Some(Self::DraftPlainBebas),
                "selesai" if plan["updates"]["status_tiket"]=="SELESAI"=>Some(Self::FinishPlainBebas),
                _=>None,
            }
        }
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
    pub(crate) fn flag(self)->&'static str {match self{Self::DraftPlainReturn|Self::FinishPlainReturn|Self::DraftPlainSupplierReturn|Self::FinishPlainSupplierReturn=>"TERAFLOW_RUST_PLAIN_RETURN",Self::DraftPlainJasa|Self::FinishPlainJasa|Self::DraftPlainTransfer|Self::FinishPlainTransfer=>"TERAFLOW_RUST_PLAIN_MANDIRI",Self::DraftPlainBebas|Self::FinishPlainBebas=>"TERAFLOW_RUST_PLAIN_BEBAS",Self::DraftPlainExternal=>"TERAFLOW_RUST_PLAIN_EXTERNAL_INCOMING",Self::DraftPlain=>"TERAFLOW_RUST_PLAIN_INCOMING",Self::DraftSupplierReturn|Self::FinishSupplierReturn=>"TERAFLOW_RUST_RETUR_KELUAR",Self::DraftReturn|Self::FinishReturn=>"TERAFLOW_RUST_RETUR_MASUK",Self::Finish=>"TERAFLOW_RUST_SIMPAN_KEDUA",Self::Draft=>"TERAFLOW_RUST_SIMPAN_SEMENTARA",Self::DraftJasa=>"TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA",Self::FinishJasa=>"TERAFLOW_RUST_SIMPAN_KEDUA_JASA",Self::DraftBebas=>"TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS",Self::FinishBebas=>"TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS",Self::DraftTransfer|Self::FinishTransfer=>"TERAFLOW_RUST_TRANSFER_SIMPAN"}}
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


#[cfg(test)]mod plain_bebas_tests{use super::*;use serde_json::json;
#[test]fn plain_bebas_modes_cannot_cross_transport_or_family(){
 let p=json!({"plain_bebas":true,"bebas":true,"queued":false,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});
 assert_eq!(Operation::parse(&p),Some(Operation::DraftPlainBebas));
 let mut final_plan=p.clone();final_plan["action"]=json!("selesai");final_plan["updates"]["status_tiket"]=json!("SELESAI");
 assert_eq!(Operation::parse(&final_plan),Some(Operation::FinishPlainBebas));
 for(k,v)in[("queued",json!(true)),("bebas",json!(false)),("jasa",json!(true)),("transfer",json!(true)),("retur",json!(true)),("retur_keluar",json!(true)),("plain",json!(true)),("plain_external",json!(true)),("inspection",json!(true)),("action",json!("lain"))]{let mut invalid=p.clone();invalid[k]=v;assert_eq!(Operation::parse(&invalid),None);}
}}

#[cfg(test)]mod plain_mandiri_tests{use super::*;use serde_json::json;
#[test]fn plain_pair_keeps_family_transport_and_inspection(){
 for family in ["jasa","transfer"]{
  let mut p=json!({"plain_mandiri":family,"queued":false,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});
  p[family]=json!(true);assert_eq!(Operation::parse(&p),Some(if family=="jasa"{Operation::DraftPlainJasa}else{Operation::DraftPlainTransfer}));
  let mut f=p.clone();f["action"]=json!("selesai");f["updates"]["status_tiket"]=json!("SELESAI");assert_eq!(Operation::parse(&f),Some(if family=="jasa"{Operation::FinishPlainJasa}else{Operation::FinishPlainTransfer}));
  f["inspection"]=json!(true);assert_eq!(Operation::parse(&f),if family=="jasa"{Some(Operation::FinishPlainJasa)}else{None});
  for(k,v)in[("queued",json!(true)),("plain_mandiri",json!("other")),("bebas",json!(true)),("retur",json!(true)),("retur_keluar",json!(true)),("plain",json!(true)),("plain_bebas",json!(true)),("inspection",json!(true)),("action",json!("other"))]{let mut q=p.clone();q[k]=v;assert_eq!(Operation::parse(&q),None);}
 }
}}


#[cfg(test)]mod plain_return_tests{use super::*;use serde_json::json;
#[test]fn return_pair_retains_inspection_and_direction(){
 for family in ["return_incoming","return_outgoing"]{
  let mut p=json!({"plain_return":family,"queued":false,"action":"sementara","inspection":false,"updates":{"status_tiket":"TERBUKA"}});
  p[if family=="return_incoming"{"retur"}else{"retur_keluar"}]=json!(true);
  assert_eq!(Operation::parse(&p),Some(if family=="return_incoming"{Operation::DraftPlainReturn}else{Operation::DraftPlainSupplierReturn}));
  let mut f=p.clone();f["action"]=json!("selesai");f["updates"]["status_tiket"]=json!("SELESAI");f["inspection"]=json!(true);assert_eq!(Operation::parse(&f),Some(if family=="return_incoming"{Operation::FinishPlainReturn}else{Operation::FinishPlainSupplierReturn}));
  for(k,v)in[("queued",json!(true)),("plain_return",json!("other")),("jasa",json!(true)),("transfer",json!(true)),("bebas",json!(true)),("plain",json!(true)),("plain_bebas",json!(true)),("plain_mandiri",json!("jasa")),("inspection",json!(true)),("action",json!("other"))]{let mut q=p.clone();q[k]=v;assert_eq!(Operation::parse(&q),None);}
 }
}}
