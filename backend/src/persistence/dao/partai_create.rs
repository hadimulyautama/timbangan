//! One insert/open Partai unit; the Native first-weigh key and number locks remain canonical.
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
 // Same order as queued Native: receipt lock, then first-weigh advisory lock.
 let reserved:Option<String>=sqlx::query_scalar("INSERT INTO timbangan_kiriman(kunci,akun_id,jalur,sidik) VALUES($1,$2,$3,$4) ON CONFLICT(kunci) DO NOTHING RETURNING kunci").bind(key).bind(actor).bind(path).bind(fp).fetch_optional(&mut *tx).await?;
 let receipt=sqlx::query("SELECT akun_id,jalur,sidik,jawaban FROM timbangan_kiriman WHERE kunci=$1 FOR UPDATE").bind(key).fetch_one(&mut *tx).await?;
 if receipt.try_get::<i32,_>("akun_id")?!=actor{return Ok((StatusCode::FORBIDDEN,json!({"tersimpan":false,"pesan":"Kunci ini milik akun lain."})))}
 if receipt.try_get::<String,_>("jalur")?!=path||receipt.try_get::<String,_>("sidik")?!=fp{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti."})))}
 if let Some(a)=receipt.try_get::<Option<String>,_>("jawaban")?{let a=serde_json::from_str(&a).map_err(|_|err("receipt"))?;tx.commit().await?;return Ok((StatusCode::OK,a))}
 if let Some(held)=super::partai_plain::hold(p,reserved.is_some()){return Ok(held)}
 let kind_code=p["ticket"]["jenis_kode"].as_str().ok_or_else(||err("kind"))?;
 let external=crate::business::models::partai_create::external_kind(kind_code);
 if external && std::env::var("TERAFLOW_RUST_PARTAI_BUAT_EKSTERNAL").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis komoditas eksternal dinonaktifkan. Periksa status dengan kunci asal."})))}
 if p["finish"]==true && std::env::var("TERAFLOW_RUST_PARTAI_BUAT_SELESAI").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis langsung selesai dinonaktifkan. Periksa status dengan kunci asal."})))}
 if p["multi"]==true && std::env::var("TERAFLOW_RUST_PARTAI_BUAT_MULTI").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis batch dinonaktifkan. Periksa status dengan kunci asal."})))}
 if (kind_code!="GABAH_BASAH" && std::env::var("TERAFLOW_RUST_PARTAI_BUAT_VARIAN").as_deref()==Ok("0")) || std::env::var("TERAFLOW_RUST_PARTAI_BUAT").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis Rust dinonaktifkan. Periksa status kiriman."})))}
 sqlx::query("SELECT pg_advisory_xact_lock($1)").bind(p["lock"].as_i64().ok_or_else(||err("lock"))?).execute(&mut *tx).await?;
 let exists:bool=sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM timbangan_transaksi WHERE kunci_kiriman=$1)").bind(key).fetch_one(&mut *tx).await?;
 if exists{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Tiket kunci ini sudah ada. Periksa status dan kirim ulang dengan kunci yang sama."})))}
 let supplier=p["ticket"]["supplier_id"].as_i64().ok_or_else(||err("supplier"))? as i32;
 let master:String=sqlx::query_scalar("SELECT to_jsonb(p)::text FROM suppliers p WHERE id=$1 FOR SHARE").bind(supplier).fetch_one(&mut *tx).await?;
 let kind:Option<String>=sqlx::query_scalar("SELECT to_jsonb(j)::text FROM timbangan_jenis j WHERE kode=$1 FOR SHARE").bind(kind_code).fetch_optional(&mut *tx).await?;
 let kind:Value=kind.map(|v|serde_json::from_str(&v)).transpose().map_err(|_|err("kind"))?.unwrap_or(Value::Null);
 sqlx::query("SELECT kunci FROM timbangan_config FOR SHARE").fetch_all(&mut *tx).await?;
 let config:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY c.kunci),'[]'::jsonb)::text FROM timbangan_config c").fetch_one(&mut *tx).await?;
 if serde_json::from_str::<Value>(&master).map_err(|_|err("supplier"))?!=p["supplier"]||kind!=p["kind"]||serde_json::from_str::<Value>(&config).map_err(|_|err("config"))?!=p["config"]{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Pemasok, aturan atau setelan berubah. Periksa isian dengan kunci yang sama."})))}
 // Broken's display name comes from the existing shared product catalog; keep that read stable.
 if kind_code=="BROKEN_MASUK" || external{
  sqlx::query("SELECT pg_advisory_xact_lock_shared(861274003)").execute(&mut *tx).await?;
  let catalog:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY kunci),'[]'::jsonb)::text FROM setelan_pabrik c WHERE kunci LIKE 'jenis_hasil_samping:%'").fetch_one(&mut *tx).await?;
  if serde_json::from_str::<Value>(&catalog).map_err(|_|err("catalog"))?!=p["catalog"]{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Master nama produk berubah. Periksa isian dengan kunci yang sama."})))}
 }
 let day=p["series"]["date"].as_str().ok_or_else(||err("date"))?;let device=p["series"]["device"].as_str().ok_or_else(||err("device"))?;let prefix=p["series"]["prefix"].as_str().ok_or_else(||err("prefix"))?;
 let current:String=sqlx::query_scalar("SELECT to_char(timezone($1,now()),'YYYY-MM-DD')").bind(p["series"]["timezone"].as_str().ok_or_else(||err("timezone"))?).fetch_one(&mut *tx).await?;
 let expected_device=p["auth"]["profile"]["perangkat_kode"].as_str().filter(|s|!s.is_empty()).unwrap_or("P0").chars().take(8).collect::<String>().to_uppercase();
 if current!=day||device!=expected_device||prefix!=format!("MSK-{}-{}-",day.replace("-",""),device){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Hari atau perangkat penomoran berubah. Periksa status dengan kunci yang sama."})))}
 let mut n:i32=sqlx::query_scalar("INSERT INTO timbangan_nomor(awalan,tanggal,perangkat,n) VALUES('MSK',$1::text::date,$2,1) ON CONFLICT(awalan,tanggal,perangkat) DO UPDATE SET n=timbangan_nomor.n+1 RETURNING n").bind(day).bind(device).fetch_one(&mut *tx).await?;
 // Keep the issued-number watermark numeric beyond suffix999; share Native's counter-row lock.
 let used:Option<i64>=sqlx::query_scalar("SELECT max(substring(kode FROM char_length($1::text)+1)::bigint) FROM timbangan_transaksi WHERE starts_with(kode,$1) AND substring(kode FROM char_length($1::text)+1) ~ '^[0-9]{1,10}$'").bind(prefix).fetch_one(&mut *tx).await?;let used=i32::try_from(used.unwrap_or(0)).map_err(|_|err("number overflow"))?;
 if used>=n{n=used.checked_add(1).ok_or_else(||err("number"))?;sqlx::query("UPDATE timbangan_nomor SET n=$3 WHERE awalan='MSK' AND tanggal=$1::text::date AND perangkat=$2").bind(day).bind(device).bind(n).execute(&mut *tx).await?;}
 let code=format!("{prefix}{n:03}");let mut ticket=p["ticket"].clone();ticket["kode"]=json!(code);
 let id:i32=sqlx::query_scalar(include_str!("simpan_sekali_insert.sql")).bind(ticket.to_string()).fetch_one(&mut *tx).await?;
 sqlx::query("INSERT INTO timbangan_muatan(transaksi_id,urutan,jenis_kode,nomor_acuan,jumlah_karung,tara_per_karung_kg,berat_acuan_kg,tara_standar_id,catatan,kualitas_id,merek_produk_id,packaging_material_id,package_size_id) SELECT $1,x.urutan,x.jenis_kode,x.nomor_acuan,x.jumlah_karung,x.tara_per_karung_kg,x.berat_acuan_kg,x.tara_standar_id,x.catatan,x.kualitas_id,x.merek_produk_id,x.packaging_material_id,x.package_size_id FROM jsonb_populate_recordset(NULL::timbangan_muatan,$2::text::jsonb) x").bind(id).bind(p["cargo"].to_string()).execute(&mut *tx).await?;
 sqlx::query("INSERT INTO timbangan_penimbangan(transaksi_id,urutan,berat_kg,waktu,petugas_id,catatan,kunci_baris) SELECT $1,x.urutan,x.berat_kg,x.waktu,x.petugas_id,x.catatan,x.kunci_baris FROM jsonb_populate_record(NULL::timbangan_penimbangan,$2::text::jsonb) x").bind(id).bind(p["step"].to_string()).execute(&mut *tx).await?;
 let mut audit=p["audit"].clone();audit["entitas_id"]=json!(code);
 sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,nilai_sesudah,perangkat_kode,ip,penulis) SELECT x.akun_id,x.akun_nama,x.aksi,x.entitas,x.entitas_id,x.ringkasan,x.nilai_sesudah,x.perangkat_kode,x.ip,'rust' FROM jsonb_populate_record(NULL::timbangan_audit,$1::text::jsonb) x").bind(audit.to_string()).execute(&mut *tx).await?;
 let mut process=p["process"].clone();process["kode"]=json!(code);sqlx::query(include_str!("simpan_kedua_process.sql")).bind(id.to_string()).bind(process.to_string()).execute(&mut *tx).await?;
 if p["multi"]==true{
  sqlx::query("INSERT INTO timbangan_penimbangan(transaksi_id,urutan,berat_kg,waktu,petugas_id,catatan,kunci_baris) SELECT $1,x.urutan,x.berat_kg,x.waktu,x.petugas_id,x.catatan,x.kunci_baris FROM jsonb_populate_recordset(NULL::timbangan_penimbangan,$2::text::jsonb) x").bind(id).bind(p["extra_steps"].to_string()).execute(&mut *tx).await?;
  sqlx::query("UPDATE timbangan_transaksi SET timbang1_kg=$2::text::numeric,updated_at=now() WHERE id=$1").bind(id).bind(p["total"].as_str().ok_or_else(||err("total"))?).execute(&mut *tx).await?;
  let mut append_audit=p["append_audit"].clone();append_audit["entitas_id"]=json!(code);
 sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,nilai_sesudah,perangkat_kode,ip,penulis) SELECT x.akun_id,x.akun_nama,x.aksi,x.entitas,x.entitas_id,x.ringkasan,x.nilai_sesudah,x.perangkat_kode,x.ip,'rust' FROM jsonb_populate_record(NULL::timbangan_audit,$1::text::jsonb) x").bind(append_audit.to_string()).execute(&mut *tx).await?;
  let mut append_process=p["append_process"].clone();append_process["kode"]=json!(code);sqlx::query(include_str!("simpan_kedua_process.sql")).bind(id.to_string()).bind(append_process.to_string()).execute(&mut *tx).await?;
 }
 if p["finish"]==true{
  sqlx::query("DELETE FROM timbangan_muatan WHERE transaksi_id=$1").bind(id).execute(&mut *tx).await?;
 sqlx::query("INSERT INTO timbangan_muatan(transaksi_id,urutan,jenis_kode,nomor_acuan,jumlah_karung,tara_per_karung_kg,berat_acuan_kg,tara_standar_id,catatan,kualitas_id,merek_produk_id,packaging_material_id,package_size_id) SELECT $1,x.urutan,x.jenis_kode,x.nomor_acuan,x.jumlah_karung,x.tara_per_karung_kg,x.berat_acuan_kg,x.tara_standar_id,x.catatan,x.kualitas_id,x.merek_produk_id,x.packaging_material_id,x.package_size_id FROM jsonb_populate_recordset(NULL::timbangan_muatan,$2::text::jsonb) x").bind(id).bind(p["final_cargo"].to_string()).execute(&mut *tx).await?;
  sqlx::query(include_str!("partai_finish_update.sql")).bind(id).bind(p["final_updates"].to_string()).execute(&mut *tx).await?;
  let mut final_audit=p["final_audit"].clone();final_audit["entitas_id"]=json!(code);
 sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,nilai_sesudah,perangkat_kode,ip,penulis) SELECT x.akun_id,x.akun_nama,x.aksi,x.entitas,x.entitas_id,x.ringkasan,x.nilai_sesudah,x.perangkat_kode,x.ip,'rust' FROM jsonb_populate_record(NULL::timbangan_audit,$1::text::jsonb) x").bind(final_audit.to_string()).execute(&mut *tx).await?;
  let mut final_process=p["final_process"].clone();final_process["kode"]=json!(code);sqlx::query(include_str!("simpan_kedua_process.sql")).bind(id.to_string()).bind(final_process.to_string()).execute(&mut *tx).await?;
 }
 let message=p["message"].as_str().ok_or_else(||err("message"))?;let query=p["query"].as_str().ok_or_else(||err("query"))?;
 let answer=json!({"kunci":key,"tersimpan":true,"peringatan":false,"pesan":message,"tujuan":format!("/timbangan/{}/{id}?{query}",if p["finish"]==true{"transaksi"}else{"partai"})});sqlx::query("UPDATE timbangan_kiriman SET jawaban=$2 WHERE kunci=$1").bind(key).bind(answer.to_string()).execute(&mut *tx).await?;
 tx.commit().await?;Ok((StatusCode::OK,answer))
}
