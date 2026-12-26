//! Atomic PostgreSQL unit of work for the regular second-weigh slice.
use laravel::db::sqlx::{self,Row};
use serde_json::{Value,json};
use laravel::prelude::StatusCode;
fn err(s:&str)->sqlx::Error{sqlx::Error::Protocol(s.into())}
pub(crate) async fn unit(p:&Value,claims:&Value,operation:crate::business::models::simpan_kedua::Operation)->Result<(StatusCode,Value),sqlx::Error>{
 let pool=laravel::db::default_connection_for::<sqlx::Postgres>().map_err(|e|err(&e.to_string()))?.native_pool().await.map_err(|e|err(&e.to_string()))?;
 let mut tx=pool.begin().await?;
 sqlx::query("SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ WRITE").execute(&mut *tx).await?;
 sqlx::query("SET LOCAL statement_timeout='2000ms'").execute(&mut *tx).await?;
 sqlx::query("SET LOCAL lock_timeout='1500ms'").execute(&mut *tx).await?;
 sqlx::query("SET LOCAL TIME ZONE 'UTC'").execute(&mut *tx).await?;
 let meta:String=sqlx::query_scalar("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan' FOR SHARE").fetch_one(&mut *tx).await?;
 let meta:Value=serde_json::from_str(&meta).map_err(|_|err("tenant"))?;
 if meta["company_id"]!=claims["company_id"]||meta["ruang_id"]!=claims["ruang_id"]{return Ok((StatusCode::FORBIDDEN,json!({"tersimpan":false,"pesan":"Ruang data perusahaan berubah."})))}
 let actor=p["actor"].as_i64().ok_or_else(||err("actor"))? as i32;
 let id=p["id"].as_i64().filter(|n|*n>0&&*n<=i32::MAX.into()).ok_or_else(||err("id"))? as i32;
 let key=p["key"].as_str().ok_or_else(||err("key"))?;
 let path=p["path"].as_str().ok_or_else(||err("path"))?;
 let fingerprint=p["fingerprint"].as_str().filter(|s|s.len()==64).ok_or_else(||err("fingerprint"))?;
 if path!=format!("/timbangan/tiket/{id}"){return Err(err("path"))}
 // Lock/compare canonical authorization before looking at a receipt.
 sqlx::query("SELECT id FROM timbangan_akun WHERE id=$1 FOR SHARE").bind(actor).fetch_one(&mut *tx).await?;
 let auth:String=sqlx::query_scalar(include_str!("simpan_kedua_auth.sql")).bind(actor).bind(claims["company_id"].as_i64().ok_or_else(||err("company"))? as i32).fetch_one(&mut *tx).await?;
 if serde_json::from_str::<Value>(&auth).map_err(|_|err("auth"))?!=p["auth"]{return Ok((StatusCode::FORBIDDEN,json!({"tersimpan":false,"pesan":"Sesi/hak akses berubah. Masuk kembali sebelum mengirim."})))}
 let plain_return=matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlainReturn|crate::business::models::simpan_kedua::Operation::FinishPlainReturn|crate::business::models::simpan_kedua::Operation::DraftPlainSupplierReturn|crate::business::models::simpan_kedua::Operation::FinishPlainSupplierReturn);
 let plain_jasa=matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlainJasa|crate::business::models::simpan_kedua::Operation::FinishPlainJasa);
 let plain_transfer=matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlainTransfer|crate::business::models::simpan_kedua::Operation::FinishPlainTransfer);
 let plain_mandiri=plain_jasa||plain_transfer;
 let plain_bebas=matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlainBebas|crate::business::models::simpan_kedua::Operation::FinishPlainBebas);
 let reserved:Option<String>=sqlx::query_scalar("INSERT INTO timbangan_kiriman(kunci,akun_id,jalur,sidik) VALUES($1,$2,$3,$4) ON CONFLICT(kunci) DO NOTHING RETURNING kunci").bind(key).bind(actor).bind(path).bind(fingerprint).fetch_optional(&mut *tx).await?;
 let receipt=sqlx::query("SELECT akun_id,jalur,sidik,jawaban FROM timbangan_kiriman WHERE kunci=$1 FOR UPDATE").bind(key).fetch_one(&mut *tx).await?;
 if receipt.try_get::<i32,_>("akun_id")?!=actor{return Ok((StatusCode::FORBIDDEN,json!({"tersimpan":false,"pesan":"Kunci ini milik akun lain."})))}
 if receipt.try_get::<String,_>("jalur")?!=path||receipt.try_get::<String,_>("sidik")?!=fingerprint{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti."})))}
 if let Some(answer)=receipt.try_get::<Option<String>,_>("jawaban")?{let answer=serde_json::from_str(&answer).map_err(|_|err("receipt"))?;tx.commit().await?;return Ok((StatusCode::OK,answer))}
 if (plain_return||plain_mandiri||plain_bebas||matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlain|crate::business::models::simpan_kedua::Operation::DraftPlainExternal))&&reserved.is_none(){return Ok((StatusCode::SERVICE_UNAVAILABLE,json!({"tersimpan":false,"pesan":"Receipt masih pending. Periksa dengan kunci asal; jangan membuat kiriman pengganti."})))}
 if std::env::var(operation.flag()).as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis Rust dinonaktifkan. Periksa status kiriman."})))}
 if plain_bebas&&(std::env::var("TERAFLOW_NATIVE_PLAIN_BEBAS_RECEIPT").as_deref()==Ok("0")||std::env::var(if operation==crate::business::models::simpan_kedua::Operation::DraftPlainBebas{"TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS"}else{"TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS"}).as_deref()==Ok("0")){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis HTML Bebas ditahan. Periksa kunci asal."})))}
 if plain_mandiri{
  let flag=match operation{crate::business::models::simpan_kedua::Operation::DraftPlainJasa=>"TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA",crate::business::models::simpan_kedua::Operation::FinishPlainJasa=>"TERAFLOW_RUST_SIMPAN_KEDUA_JASA",_=>"TERAFLOW_RUST_TRANSFER_SIMPAN"};
  if std::env::var(flag).as_deref()==Ok("0")||std::env::var("TERAFLOW_NATIVE_PLAIN_MANDIRI_RECEIPT").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis HTML mandiri ditahan. Periksa kunci asal."})))}
 }
 if plain_return{
  let incoming=matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlainReturn|crate::business::models::simpan_kedua::Operation::FinishPlainReturn);
  if std::env::var(if incoming{"TERAFLOW_RUST_RETUR_MASUK"}else{"TERAFLOW_RUST_RETUR_KELUAR"}).as_deref()==Ok("0")||std::env::var("TERAFLOW_NATIVE_PLAIN_RETURN_RECEIPT").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis HTML retur ditahan. Periksa kunci asal."})))}
 }
 let external_plain=operation==crate::business::models::simpan_kedua::Operation::DraftPlainExternal;
 let plain=external_plain||operation==crate::business::models::simpan_kedua::Operation::DraftPlain;
 if plain&&(std::env::var("TERAFLOW_RUST_SIMPAN_SEMENTARA").as_deref()==Ok("0")||std::env::var("TERAFLOW_NATIVE_PLAIN_RECEIPT").as_deref()==Ok("0")){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis HTML Rust ditahan. Periksa receipt dengan kunci asal."})))}
 let row=sqlx::query("SELECT to_jsonb(t)::text AS ticket FROM timbangan_transaksi t WHERE id=$1 FOR UPDATE").bind(id).fetch_one(&mut *tx).await?;
 let ticket:Value=serde_json::from_str(&row.try_get::<String,_>("ticket")?).map_err(|_|err("ticket"))?;
 let owner=match operation {
  crate::business::models::simpan_kedua::Operation::DraftPlainJasa|crate::business::models::simpan_kedua::Operation::FinishPlainJasa|crate::business::models::simpan_kedua::Operation::DraftJasa|crate::business::models::simpan_kedua::Operation::FinishJasa=>ticket["jasa"]==true&&ticket["supplier_id"].is_null()&&ticket["pelanggan_id"].as_i64().is_some_and(|id|id>0),
  _=>ticket["jasa"]==false&&ticket["pelanggan_id"].is_null(),
 };
 let free=plain_bebas||matches!(operation,crate::business::models::simpan_kedua::Operation::DraftBebas|crate::business::models::simpan_kedua::Operation::FinishBebas);
 let rule:Value=if free{serde_json::from_str(ticket["aturan_snapshot"].as_str().unwrap_or("")).unwrap_or(Value::Null)}else{Value::Null};
 let free_scope=ticket["arah"]=="BEBAS"&&ticket["jenis_kode"]=="BEBAS"&&ticket["jasa"]==false&&ticket["supplier_id"].is_null()&&(ticket["pelanggan_id"].is_null()||ticket["pelanggan_id"].as_i64().is_some_and(|id|id>0))&&rule["kode"]=="BEBAS"&&rule["arah"]=="BEBAS"&&rule["sumber_tara"]=="MANUAL"&&rule["acuan"]=="TIDAK_ADA"&&rule["ambang_jenis"]=="TIDAK_ADA";
 let manual=plain_transfer||matches!(operation,crate::business::models::simpan_kedua::Operation::DraftTransfer|crate::business::models::simpan_kedua::Operation::FinishTransfer);
 let customer_return=matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlainReturn|crate::business::models::simpan_kedua::Operation::FinishPlainReturn|crate::business::models::simpan_kedua::Operation::DraftReturn|crate::business::models::simpan_kedua::Operation::FinishReturn);
 let supplier_return=matches!(operation,crate::business::models::simpan_kedua::Operation::DraftPlainSupplierReturn|crate::business::models::simpan_kedua::Operation::FinishPlainSupplierReturn|crate::business::models::simpan_kedua::Operation::DraftSupplierReturn|crate::business::models::simpan_kedua::Operation::FinishSupplierReturn);
 let scoped=if supplier_return{crate::business::models::return_outgoing::ticket(&ticket)}else if customer_return{crate::business::models::return_incoming::ticket(&ticket)}else if manual{crate::business::models::transfer_manual::ticket(&ticket)}else{(if free{free_scope}else{ticket["arah"]=="MASUK"&&owner})&&ticket["cara_timbang"]=="DUA_KALI"&&["jasa_id","pengiriman_pk_id","pengiriman_snapshot","lintasan_transfer","purchase_batch_id","pk_purchase_batch_id"].iter().all(|k|ticket[*k].is_null())};
 if external_plain&&std::env::var("TERAFLOW_NATIVE_PLAIN_EXTERNAL_RECEIPT").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Receipt Native hasil samping ditahan. Periksa kunci asal."})))}
 if plain&&(!(if external_plain{crate::business::models::first_incoming::external_kind(ticket["jenis_kode"].as_str().unwrap_or(""))}else{["GABAH_BASAH","GABAH_KERING","BERAS_PK","BROKEN_MASUK","BERAS_MASUK"].contains(&ticket["jenis_kode"].as_str().unwrap_or(""))})||!ticket["supplier_id"].as_i64().is_some_and(|x|x>0)){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Tiket di luar scope HTML reguler."})))}
 if plain_bebas&&!ticket["pelanggan_id"].as_i64().is_some_and(|id|id>0){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Pelanggan HTML Bebas di luar scope."})))}
 if plain_jasa{let rule:Value=serde_json::from_str(ticket["aturan_snapshot"].as_str().unwrap_or("")).unwrap_or(Value::Null);if !["GABAH_BASAH","GABAH_KERING","BERAS_PK","BERAS_MASUK"].contains(&ticket["jenis_kode"].as_str().unwrap_or(""))||rule["boleh_jasa"]!=true||!ticket["pihak_nama"].is_null(){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Titipan HTML di luar scope tanpa pesanan."})))}}
 let binding:bool=sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM timbangan_siklus_pengiriman WHERE transaksi_id=$1)").bind(id).fetch_one(&mut *tx).await?;
 let cargo:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(m) ORDER BY m.urutan,m.id),'[]'::jsonb)::text FROM timbangan_muatan m WHERE m.transaksi_id=$1").bind(id).fetch_one(&mut *tx).await?;
 let cargo:Value=serde_json::from_str(&cargo).map_err(|_|err("cargo"))?;
 let config:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY c.kunci),'[]'::jsonb)::text FROM timbangan_config c").fetch_one(&mut *tx).await?;
 if (manual&&!cargo.as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]=="TRANSFER"))||!scoped||binding||ticket["status_tiket"]!="TERBUKA"||ticket["status_transaksi"]!="AKTIF"||ticket!=p["snapshot"]["ticket"]||cargo!=p["snapshot"]["cargo"]||serde_json::from_str::<Value>(&config).map_err(|_|err("config"))?!=p["config"]{
  return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Tiket atau acuan berubah. Periksa status tiket dengan kunci yang sama sebelum melanjutkan."})))
 }
 if customer_return{
  if !cargo.as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]=="RETUR_PELANGGAN"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Muatan retur berubah. Periksa tiket dengan kunci asal."})))}
  // The PadiFlow writer also takes this ticket FOR UPDATE before linking.
  // Read only: no stock, return receipt or callback is owned by this unit.
  for table in ["timbangan_klaim","retur_rincian","customer_returns"]{
   let exists:bool=sqlx::query_scalar("SELECT to_regclass($1) IS NOT NULL").bind(table).fetch_one(&mut *tx).await?;
   if exists{let linked:bool=sqlx::query_scalar(if table=="timbangan_klaim"{"SELECT EXISTS(SELECT 1 FROM timbangan_klaim WHERE transaksi_id=$1 AND status<>'dilepas')"}else if table=="retur_rincian"{"SELECT EXISTS(SELECT 1 FROM retur_rincian WHERE timbangan_transaksi_id=$1)"}else{"SELECT EXISTS(SELECT 1 FROM customer_returns WHERE timbangan_transaksi_id=$1)"}).bind(id).fetch_one(&mut *tx).await?;if linked{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Retur sudah tertaut ke PadiFlow. Periksa ulang dengan kunci yang sama melalui jalur Native."})))}}
  }
 }
 if supplier_return{
  if !cargo.as_array().is_some_and(|a|a.len()==1&&a[0]["jenis_kode"]=="RETUR_SUPPLIER"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Muatan retur supplier berubah. Periksa kunci asal."})))}
  let klaim:bool=sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM timbangan_klaim WHERE transaksi_id=$1 AND status<>'dilepas')").bind(id).fetch_one(&mut *tx).await?;
  if klaim{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Retur supplier sudah tertaut. Periksa ulang kunci yang sama melalui jalur Native."})))}
  let exists:bool=sqlx::query_scalar("SELECT to_regclass('retur_supplier') IS NOT NULL").fetch_one(&mut *tx).await?;
  if exists{let linked:bool=sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM retur_supplier WHERE timbangan_transaksi_id=$1 OR penerimaan_tiket_id=$1)").bind(id).fetch_one(&mut *tx).await?;if linked{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Retur supplier sudah tertaut. Periksa ulang kunci yang sama melalui jalur Native."})))}}
 }
 if plain||plain_bebas||plain_mandiri||plain_return{
  // Same linked exclusion as the #96 Native rollback floor, under ticket lock.
  for(table,query)in[
   ("timbangan_klaim","SELECT EXISTS(SELECT 1 FROM timbangan_klaim WHERE transaksi_id=$1 AND status<>'dilepas' AND pemakai IN ('penerimaan','penolakan','retur_supplier','retur_pelanggan'))"),
   ("purchase_batches","SELECT EXISTS(SELECT 1 FROM purchase_batches WHERE timbangan_transaksi_id=$1)"),
   ("pk_purchase_batches","SELECT EXISTS(SELECT 1 FROM pk_purchase_batches WHERE timbangan_transaksi_id=$1)"),
   ("retur_supplier","SELECT EXISTS(SELECT 1 FROM retur_supplier WHERE timbangan_transaksi_id=$1 OR penerimaan_tiket_id=$1)"),
   ("customer_returns","SELECT EXISTS(SELECT 1 FROM customer_returns WHERE timbangan_transaksi_id=$1)"),
   ("retur_rincian","SELECT EXISTS(SELECT 1 FROM retur_rincian WHERE timbangan_transaksi_id=$1)")]{
   let exists:bool=sqlx::query_scalar("SELECT to_regclass($1) IS NOT NULL").bind(table).fetch_one(&mut *tx).await?;
   if exists{let linked:bool=sqlx::query_scalar(query).bind(id).fetch_one(&mut *tx).await?;if linked{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Tiket sudah tertaut. Periksa ulang key asal melalui Native."})))}}
  }
 }
 let updates=p["updates"].to_string();
 sqlx::query(include_str!("simpan_kedua_update.sql")).bind(id).bind(&updates).execute(&mut *tx).await?;
 if !p["cargo"].is_null(){
  sqlx::query("DELETE FROM timbangan_muatan WHERE transaksi_id=$1").bind(id).execute(&mut *tx).await?;
  sqlx::query("INSERT INTO timbangan_muatan(transaksi_id,urutan,jenis_kode,nomor_acuan,jumlah_karung,tara_per_karung_kg,berat_acuan_kg,tara_standar_id,catatan,kualitas_id,merek_produk_id,packaging_material_id,package_size_id) SELECT $1,x.urutan,x.jenis_kode,x.nomor_acuan,x.jumlah_karung,x.tara_per_karung_kg,x.berat_acuan_kg,x.tara_standar_id,x.catatan,x.kualitas_id,x.merek_produk_id,x.packaging_material_id,x.package_size_id FROM jsonb_populate_recordset(NULL::timbangan_muatan,$2::text::jsonb) x").bind(id).bind(p["cargo"].to_string()).execute(&mut *tx).await?;
 }
 sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,nilai_sesudah,perangkat_kode,ip,penulis) SELECT x.akun_id,x.akun_nama,x.aksi,x.entitas,x.entitas_id,x.ringkasan,x.nilai_sesudah,x.perangkat_kode,x.ip,'rust' FROM jsonb_populate_record(NULL::timbangan_audit,$1::text::jsonb) x").bind(p["audit"].to_string()).execute(&mut *tx).await?;
 if p["inspection"]==true{
  let existing:Option<i32>=sqlx::query_scalar("SELECT id FROM timbangan_pemeriksaan WHERE transaksi_id=$1 AND status='DIBUKA' LIMIT 1").bind(id).fetch_optional(&mut *tx).await?;
  if existing.is_none(){
   let check:i32=sqlx::query_scalar("INSERT INTO timbangan_pemeriksaan(transaksi_id,dibuka_oleh_id,status,created_at,updated_at) VALUES($1,$2,'DIBUKA',now(),now()) RETURNING id").bind(id).bind(actor).fetch_one(&mut *tx).await?;
   sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,penulis) VALUES($1,$2,'PEMERIKSAAN_DIBUKA','pemeriksaan',$3,$4,'rust')").bind(actor).bind(p["audit"]["akun_nama"].as_str()).bind(check.to_string()).bind(format!("{}: {}",ticket["kode"].as_str().unwrap_or(""),p["updates"]["status_kontrol"].as_str().unwrap_or(""))).execute(&mut *tx).await?;
  }
 }
 sqlx::query(include_str!("simpan_kedua_process.sql")).bind(id.to_string()).bind(p["process"].to_string()).execute(&mut *tx).await?;
 let answer=p["answer"].clone();
 sqlx::query("UPDATE timbangan_kiriman SET jawaban=$2 WHERE kunci=$1").bind(key).bind(answer.to_string()).execute(&mut *tx).await?;
 tx.commit().await?;
 Ok((StatusCode::OK,answer))
}
