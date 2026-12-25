//! Shared HTML-only guards. Queued units retain their existing semantics.
use laravel::db::sqlx::{self};use laravel::prelude::StatusCode;use serde_json::{Value,json};
pub(crate) fn hold(p:&Value,reserved:bool)->Option<(StatusCode,Value)>{
 if p["plain_partai"]!=true{return None}
 if !reserved{return Some((StatusCode::SERVICE_UNAVAILABLE,json!({"tersimpan":false,"pesan":"Receipt Partai masih pending. Periksa dengan kunci asal; jangan membuat kiriman pengganti."})))}
 if std::env::var("TERAFLOW_RUST_PLAIN_PARTAI").as_deref()==Ok("0")||std::env::var("TERAFLOW_NATIVE_PLAIN_PARTAI_RECEIPT").as_deref()==Ok("0"){return Some((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulisan HTML Partai ditahan. Periksa receipt dengan kunci asal."})))}None
}
pub(crate) async fn linked(tx:&mut sqlx::Transaction<'_,sqlx::Postgres>,id:i32)->Result<bool,sqlx::Error>{
 for(table,query)in[("purchase_batches","SELECT EXISTS(SELECT 1 FROM purchase_batches WHERE timbangan_transaksi_id=$1)"),("pk_purchase_batches","SELECT EXISTS(SELECT 1 FROM pk_purchase_batches WHERE timbangan_transaksi_id=$1)"),("retur_supplier","SELECT EXISTS(SELECT 1 FROM retur_supplier WHERE timbangan_transaksi_id=$1)"),("retur_supplier","SELECT EXISTS(SELECT 1 FROM retur_supplier WHERE penerimaan_tiket_id=$1)"),("customer_returns","SELECT EXISTS(SELECT 1 FROM customer_returns WHERE timbangan_transaksi_id=$1)"),("retur_rincian","SELECT EXISTS(SELECT 1 FROM retur_rincian WHERE timbangan_transaksi_id=$1)"),("timbangan_klaim","SELECT EXISTS(SELECT 1 FROM timbangan_klaim WHERE transaksi_id=$1 AND status<>'dilepas' AND pemakai IN ('penerimaan','penolakan','retur_supplier','retur_pelanggan'))"),("timbangan_siklus_pengiriman","SELECT EXISTS(SELECT 1 FROM timbangan_siklus_pengiriman WHERE transaksi_id=$1)")]{
  let exists:bool=sqlx::query_scalar("SELECT to_regclass($1) IS NOT NULL").bind(table).fetch_one(&mut **tx).await?;
  if exists{let bound:bool=sqlx::query_scalar(query).bind(id).fetch_one(&mut **tx).await?;if bound{return Ok(true)}}
 }Ok(false)
}
#[cfg(test)]mod tests{use super::*;use serde_json::json;#[test]fn queued_pending_semantics_unchanged_plain_pending_never_adopted(){assert!(hold(&json!({"queued":true}),false).is_none());assert_eq!(hold(&json!({"plain_partai":true}),false).unwrap().0,StatusCode::SERVICE_UNAVAILABLE);}}
