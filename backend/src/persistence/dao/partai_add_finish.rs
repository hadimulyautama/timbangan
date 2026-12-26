//! Atomically append one final reading and close an existing queued Partai ticket.
use laravel::db::sqlx::{self,Row};
use laravel::prelude::StatusCode;
use serde_json::{Value,json};
fn err(s:&str)->sqlx::Error{sqlx::Error::Protocol(s.into())}
pub(crate) async fn unit(p:&Value,claims:&Value)->Result<(StatusCode,Value),sqlx::Error>{
 let pool=laravel::db::default_connection_for::<sqlx::Postgres>().map_err(|e|err(&e.to_string()))?.native_pool().await.map_err(|e|err(&e.to_string()))?;let mut tx=pool.begin().await?;
 for s in ["SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ WRITE","SET LOCAL statement_timeout='2000ms'","SET LOCAL lock_timeout='1500ms'","SET LOCAL TIME ZONE 'UTC'"]{sqlx::query(s).execute(&mut *tx).await?;}
 let meta:String=sqlx::query_scalar("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan' FOR SHARE").fetch_one(&mut *tx).await?;let meta:Value=serde_json::from_str(&meta).map_err(|_|err("tenant"))?;
 if meta["company_id"]!=claims["company_id"]||meta["ruang_id"]!=claims["ruang_id"]{return Ok((StatusCode::FORBIDDEN,json!({"tersimpan":false,"pesan":"Ruang data perusahaan berubah."})))}
 let actor=p["actor"].as_i64().ok_or_else(||err("actor"))? as i32;let key=p["key"].as_str().ok_or_else(||err("key"))?;let path=p["path"].as_str().ok_or_else(||err("path"))?;let fp=p["fingerprint"].as_str().filter(|s|s.len()==64).ok_or_else(||err("fingerprint"))?;
 sqlx::query("SELECT id FROM timbangan_akun WHERE id=$1 FOR SHARE").bind(actor).fetch_one(&mut *tx).await?;
 let auth:String=sqlx::query_scalar(include_str!("simpan_kedua_auth.sql")).bind(actor).bind(claims["company_id"].as_i64().ok_or_else(||err("company"))? as i32).fetch_one(&mut *tx).await?;
 if serde_json::from_str::<Value>(&auth).map_err(|_|err("auth"))?!=p["auth"]{return Ok((StatusCode::FORBIDDEN,json!({"tersimpan":false,"pesan":"Sesi/hak akses berubah. Masuk kembali sebelum mengirim."})))}
 // Same order as queued Native: receipt lock, then the existing Partai ticket lock.
 let reserved:Option<String>=sqlx::query_scalar("INSERT INTO timbangan_kiriman(kunci,akun_id,jalur,sidik) VALUES($1,$2,$3,$4) ON CONFLICT(kunci) DO NOTHING RETURNING kunci").bind(key).bind(actor).bind(path).bind(fp).fetch_optional(&mut *tx).await?;
 let receipt=sqlx::query("SELECT akun_id,jalur,sidik,jawaban FROM timbangan_kiriman WHERE kunci=$1 FOR UPDATE").bind(key).fetch_one(&mut *tx).await?;
 if receipt.try_get::<i32,_>("akun_id")?!=actor{return Ok((StatusCode::FORBIDDEN,json!({"tersimpan":false,"pesan":"Kunci ini milik akun lain."})))}
 if receipt.try_get::<String,_>("jalur")?!=path||receipt.try_get::<String,_>("sidik")?!=fp{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti."})))}
 if let Some(a)=receipt.try_get::<Option<String>,_>("jawaban")?{let a=serde_json::from_str(&a).map_err(|_|err("receipt"))?;tx.commit().await?;return Ok((StatusCode::OK,a))}
 if let Some(held)=super::partai_plain::hold(p,reserved.is_some()){return Ok(held)}
 if std::env::var("TERAFLOW_RUST_PARTAI_TAMBAH_SELESAI").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis Rust dinonaktifkan. Periksa status kiriman."})))}
 if p["batch"]==true && std::env::var("TERAFLOW_RUST_PARTAI_BATCH_LANJUT").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis batch lanjutan dinonaktifkan. Periksa status dengan kunci asal."})))}
 let id=p["id"].as_i64().ok_or_else(||err("id"))? as i32;
 let raw:String=sqlx::query_scalar("SELECT to_jsonb(t)::text FROM timbangan_transaksi t WHERE id=$1 FOR UPDATE").bind(id).fetch_one(&mut *tx).await?;
 let ticket:Value=serde_json::from_str(&raw).map_err(|_|err("ticket"))?;
 if p["plain_partai"]==true&&super::partai_plain::linked(&mut tx,id).await?{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Tiket Partai sudah tertaut. Periksa tiket melalui jalur existing."})))}
 let rows=sqlx::query("SELECT id FROM timbangan_muatan WHERE transaksi_id=$1 FOR UPDATE").bind(id).fetch_all(&mut *tx).await?;let _=rows;
 sqlx::query("SELECT id FROM timbangan_penimbangan WHERE transaksi_id=$1 FOR UPDATE").bind(id).fetch_all(&mut *tx).await?;
 let cargo:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(m) ORDER BY m.urutan,m.id),'[]'::jsonb)::text FROM timbangan_muatan m WHERE transaksi_id=$1").bind(id).fetch_one(&mut *tx).await?;
 let steps:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(s) ORDER BY s.urutan,s.id),'[]'::jsonb)::text FROM timbangan_penimbangan s WHERE transaksi_id=$1").bind(id).fetch_one(&mut *tx).await?;
 let cargo:Value=serde_json::from_str(&cargo).map_err(|_|err("cargo"))?;let steps:Value=serde_json::from_str(&steps).map_err(|_|err("steps"))?;
 sqlx::query("SELECT kunci FROM timbangan_config FOR SHARE").fetch_all(&mut *tx).await?;
 let config:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY c.kunci),'[]'::jsonb)::text FROM timbangan_config c").fetch_one(&mut *tx).await?;
 let bound:bool=sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM timbangan_siklus_pengiriman WHERE transaksi_id=$1)").bind(id).fetch_one(&mut *tx).await?;
 if bound || !crate::business::models::partai_add_finish::scope(&ticket) || ticket!=p["snapshot"]["ticket"] || cargo!=p["snapshot"]["cargo"] || steps!=p["snapshot"]["steps"] || serde_json::from_str::<Value>(&config).map_err(|_|err("config"))?!=p["config"] {return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Tiket atau setelan berubah. Periksa status dengan kunci yang sama sebelum melanjutkan."})))}
 let seen:bool=sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM timbangan_penimbangan WHERE transaksi_id=$1 AND left(kunci_baris,36)=$2)").bind(id).bind(key).fetch_one(&mut *tx).await?;
 if seen{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Baris kunci ini sudah ada. Periksa status dan kirim ulang dengan kunci yang sama."})))}
 if let Some(creator)=ticket["dibuat_oleh_id"].as_i64(){let user:Option<i32>=sqlx::query_scalar("SELECT user_id FROM timbangan_akun WHERE id=$1 FOR SHARE").bind(creator as i32).fetch_optional(&mut *tx).await?.flatten();if serde_json::to_value(user).map_err(|_|err("creator"))?!=p["process"]["pelaksana_id"]{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Pemilik proses berubah. Periksa tiket dengan kunci yang sama."})))}}
 if !p["cargo"].is_null(){
  sqlx::query("DELETE FROM timbangan_muatan WHERE transaksi_id=$1").bind(id).execute(&mut *tx).await?;
  sqlx::query("INSERT INTO timbangan_muatan(transaksi_id,urutan,jenis_kode,nomor_acuan,jumlah_karung,tara_per_karung_kg,berat_acuan_kg,tara_standar_id,catatan,kualitas_id,merek_produk_id,packaging_material_id,package_size_id) SELECT $1,x.urutan,x.jenis_kode,x.nomor_acuan,x.jumlah_karung,x.tara_per_karung_kg,x.berat_acuan_kg,x.tara_standar_id,x.catatan,x.kualitas_id,x.merek_produk_id,x.packaging_material_id,x.package_size_id FROM jsonb_populate_recordset(NULL::timbangan_muatan,$2::text::jsonb) x").bind(id).bind(p["cargo"].to_string()).execute(&mut *tx).await?;
 }
 sqlx::query("INSERT INTO timbangan_penimbangan(transaksi_id,urutan,berat_kg,waktu,petugas_id,catatan,kunci_baris) SELECT $1,x.urutan,x.berat_kg,x.waktu,x.petugas_id,x.catatan,x.kunci_baris FROM jsonb_populate_record(NULL::timbangan_penimbangan,$2::text::jsonb) x").bind(id).bind(p["step"].to_string()).execute(&mut *tx).await?;
 if p["batch"]==true{
 sqlx::query("INSERT INTO timbangan_penimbangan(transaksi_id,urutan,berat_kg,waktu,petugas_id,catatan,kunci_baris) SELECT $1,x.urutan,x.berat_kg,x.waktu,x.petugas_id,x.catatan,x.kunci_baris FROM jsonb_populate_recordset(NULL::timbangan_penimbangan,$2::text::jsonb) x").bind(id).bind(p["extra_steps"].to_string()).execute(&mut *tx).await?;
 }
 sqlx::query(include_str!("partai_finish_update.sql")).bind(id).bind(p["updates"].to_string()).execute(&mut *tx).await?;
 sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,nilai_sesudah,perangkat_kode,ip,penulis) SELECT x.akun_id,x.akun_nama,x.aksi,x.entitas,x.entitas_id,x.ringkasan,x.nilai_sesudah,x.perangkat_kode,x.ip,'rust' FROM jsonb_populate_record(NULL::timbangan_audit,$1::text::jsonb) x").bind(p["append_audit"].to_string()).execute(&mut *tx).await?;
 sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,nilai_sesudah,perangkat_kode,ip,penulis) SELECT x.akun_id,x.akun_nama,x.aksi,x.entitas,x.entitas_id,x.ringkasan,x.nilai_sesudah,x.perangkat_kode,x.ip,'rust' FROM jsonb_populate_record(NULL::timbangan_audit,$1::text::jsonb) x").bind(p["audit"].to_string()).execute(&mut *tx).await?;
 sqlx::query(include_str!("simpan_kedua_process.sql")).bind(id.to_string()).bind(p["process"].to_string()).execute(&mut *tx).await?;
 let answer=p["answer"].clone();sqlx::query("UPDATE timbangan_kiriman SET jawaban=$2 WHERE kunci=$1").bind(key).bind(answer.to_string()).execute(&mut *tx).await?;
 tx.commit().await?;Ok((StatusCode::OK,answer))
}
