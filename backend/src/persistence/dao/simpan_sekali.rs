//! One insert/close unit; the Native first-weigh key and number locks remain canonical.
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
 if p["plain_bebas"]==true&&reserved.is_none(){return Ok((StatusCode::SERVICE_UNAVAILABLE,json!({"tersimpan":false,"pesan":"Receipt masih pending. Periksa kunci asal."})))}
 if p["plain_bebas"]==true&&(std::env::var("TERAFLOW_RUST_PLAIN_BEBAS").as_deref()==Ok("0")||std::env::var("TERAFLOW_NATIVE_PLAIN_BEBAS_RECEIPT").as_deref()==Ok("0")){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis HTML Bebas ditahan. Periksa kunci asal."})))}
 if std::env::var("TERAFLOW_RUST_SIMPAN_BEBAS_SEKALI").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis Rust dinonaktifkan. Periksa status kiriman."})))}
 let extended_driver=crate::business::models::first_driver::extended(p);let new_vehicle=crate::business::models::first_vehicle::new_vehicle(p);
 let extended_identity=extended_driver||new_vehicle||!p["ticket"]["nomor_polisi"].is_null();
 if extended_identity&&std::env::var("TERAFLOW_RUST_BEBAS_SEKALI_IDENTITAS").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis identitas Sekali dinonaktifkan. Periksa status dengan kunci asal."})))}
 if extended_driver&&std::env::var("TERAFLOW_RUST_FIRST_DRIVER_IDENTITY").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis identitas sopir dinonaktifkan. Periksa status dengan kunci asal."})))}
 if new_vehicle&&std::env::var("TERAFLOW_RUST_FIRST_NEW_VEHICLE").as_deref()==Ok("0"){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Penulis kendaraan baru dinonaktifkan. Periksa status dengan kunci asal."})))}
 sqlx::query("SELECT pg_advisory_xact_lock($1)").bind(p["lock"].as_i64().ok_or_else(||err("lock"))?).execute(&mut *tx).await?;
 let exists:bool=sqlx::query_scalar("SELECT EXISTS(SELECT 1 FROM timbangan_transaksi WHERE kunci_kiriman=$1)").bind(key).fetch_one(&mut *tx).await?;
 if exists{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Tiket kunci ini sudah ada. Periksa status dan kirim ulang dengan kunci yang sama."})))}
 let customer=p["ticket"]["pelanggan_id"].as_i64().ok_or_else(||err("customer"))? as i32;
 let master:String=sqlx::query_scalar("SELECT to_jsonb(p)::text FROM pelanggan p WHERE id=$1 FOR SHARE").bind(customer).fetch_one(&mut *tx).await?;
 let kind:String=sqlx::query_scalar("SELECT to_jsonb(j)::text FROM timbangan_jenis j WHERE kode='BEBAS' FOR SHARE").fetch_one(&mut *tx).await?;
 let prepared_driver=if extended_driver{
  match super::first_driver::prepare(&mut tx,p).await?{Some(v)=>Some(v),None=>return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Identitas atau alias sopir berubah. Periksa isian dengan kunci yang sama."})))}
 }else{
 let driver:String=sqlx::query_scalar("SELECT to_jsonb(s)::text FROM timbangan_sopir s WHERE id=$1 FOR SHARE").bind(p["driver"]["id"].as_i64().ok_or_else(||err("driver"))? as i32).fetch_one(&mut *tx).await?;
 let aliases:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(a) ORDER BY kunci_nama),'[]'::jsonb)::text FROM timbangan_sopir_alias a WHERE kunci_nama=$1").bind(p["driver"]["kunci_nama"].as_str().ok_or_else(||err("driver key"))?).fetch_one(&mut *tx).await?;
  if serde_json::from_str::<Value>(&driver).map_err(|_|err("driver"))?!=p["driver"]||serde_json::from_str::<Value>(&aliases).map_err(|_|err("aliases"))?!=p["driver_aliases"]{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Pelanggan, aturan atau setelan berubah. Periksa isian dengan kunci yang sama."})))}
  None
 };
 let vehicle=if let Some(id)=p["vehicle"]["id"].as_i64(){let v:String=sqlx::query_scalar("SELECT to_jsonb(v)::text FROM timbangan_kendaraan v WHERE id=$1 FOR SHARE").bind(id as i32).fetch_one(&mut *tx).await?;serde_json::from_str::<Value>(&v).map_err(|_|err("vehicle"))?}else{Value::Null};
 if vehicle!=p["vehicle"]{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Master kendaraan berubah. Periksa isian dengan kunci yang sama."})))}
 sqlx::query("SELECT kunci FROM timbangan_config FOR SHARE").fetch_all(&mut *tx).await?;
 let config:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY c.kunci),'[]'::jsonb)::text FROM timbangan_config c").fetch_one(&mut *tx).await?;
 if serde_json::from_str::<Value>(&master).map_err(|_|err("customer"))?!=p["customer"]||serde_json::from_str::<Value>(&kind).map_err(|_|err("kind"))?!=p["kind"]||serde_json::from_str::<Value>(&config).map_err(|_|err("config"))?!=p["config"]{return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Pelanggan, aturan atau setelan berubah. Periksa isian dengan kunci yang sama."})))}
 let day=p["series"]["date"].as_str().ok_or_else(||err("date"))?;let device=p["series"]["device"].as_str().ok_or_else(||err("device"))?;let prefix=p["series"]["prefix"].as_str().ok_or_else(||err("prefix"))?;
 let current:String=sqlx::query_scalar("SELECT to_char(timezone($1,now()),'YYYY-MM-DD')").bind(p["series"]["timezone"].as_str().ok_or_else(||err("timezone"))?).fetch_one(&mut *tx).await?;
 let expected_device=p["auth"]["profile"]["perangkat_kode"].as_str().filter(|s|!s.is_empty()).unwrap_or("P0").chars().take(8).collect::<String>().to_uppercase();
 if current!=day||device!=expected_device||prefix!=format!("BBS-{}-{}-",day.replace("-",""),device){return Ok((StatusCode::CONFLICT,json!({"tersimpan":false,"pesan":"Hari atau perangkat penomoran berubah. Periksa status dengan kunci yang sama."})))}
 let new_vehicle_id=if new_vehicle{
  let plate=p["new_vehicle"]["nomor_polisi"].as_str().ok_or_else(||err("new vehicle"))?;
  sqlx::query("INSERT INTO timbangan_kendaraan(nomor_polisi,status) VALUES($1,'aktif') ON CONFLICT(nomor_polisi) DO NOTHING").bind(plate).execute(&mut *tx).await?;
  Some(sqlx::query_scalar::<_,i32>("SELECT id FROM timbangan_kendaraan WHERE nomor_polisi=$1 FOR SHARE").bind(plate).fetch_one(&mut *tx).await?)
 }else{None};
 let resolved_driver=if let Some(ref v)=prepared_driver{Some(super::first_driver::finish(&mut tx,v).await?)}else{None};
 let mut n:i32=sqlx::query_scalar("INSERT INTO timbangan_nomor(awalan,tanggal,perangkat,n) VALUES('BBS',$1::text::date,$2,1) ON CONFLICT(awalan,tanggal,perangkat) DO UPDATE SET n=timbangan_nomor.n+1 RETURNING n").bind(day).bind(device).fetch_one(&mut *tx).await?;
 let highest:Option<String>=sqlx::query_scalar("SELECT max(kode) FROM timbangan_transaksi WHERE kode LIKE $1").bind(format!("{prefix}%")).fetch_one(&mut *tx).await?;
 let used=highest.as_deref().and_then(|s|s.rsplit('-').next()).and_then(|s|s.parse::<i32>().ok()).unwrap_or(0);
 if used>=n{n=used.checked_add(1).ok_or_else(||err("number"))?;sqlx::query("UPDATE timbangan_nomor SET n=$3 WHERE awalan='BBS' AND tanggal=$1::text::date AND perangkat=$2").bind(day).bind(device).bind(n).execute(&mut *tx).await?;}
 let code=format!("{prefix}{n:03}");let mut ticket=p["ticket"].clone();ticket["kode"]=json!(code);
 if let Some(id)=new_vehicle_id{ticket["kendaraan_id"]=json!(id);}if let Some(ref name)=resolved_driver{ticket["nama_sopir"]=json!(name);}
 let id:i32=sqlx::query_scalar(include_str!("simpan_sekali_insert.sql")).bind(ticket.to_string()).fetch_one(&mut *tx).await?;
 sqlx::query("INSERT INTO timbangan_muatan(transaksi_id,urutan,jenis_kode,nomor_acuan,jumlah_karung,tara_per_karung_kg,berat_acuan_kg,tara_standar_id,catatan,kualitas_id,merek_produk_id,packaging_material_id,package_size_id) SELECT $1,x.urutan,x.jenis_kode,x.nomor_acuan,x.jumlah_karung,x.tara_per_karung_kg,x.berat_acuan_kg,x.tara_standar_id,x.catatan,x.kualitas_id,x.merek_produk_id,x.packaging_material_id,x.package_size_id FROM jsonb_populate_recordset(NULL::timbangan_muatan,$2::text::jsonb) x").bind(id).bind(p["cargo"].to_string()).execute(&mut *tx).await?;
 let mut audit=p["audit"].clone();audit["entitas_id"]=json!(code);
 sqlx::query("INSERT INTO timbangan_audit(akun_id,akun_nama,aksi,entitas,entitas_id,ringkasan,nilai_sesudah,perangkat_kode,ip,penulis) SELECT x.akun_id,x.akun_nama,x.aksi,x.entitas,x.entitas_id,x.ringkasan,x.nilai_sesudah,x.perangkat_kode,x.ip,'rust' FROM jsonb_populate_record(NULL::timbangan_audit,$1::text::jsonb) x").bind(audit.to_string()).execute(&mut *tx).await?;
 let mut process=p["process"].clone();process["kode"]=json!(code);if let Some(id)=new_vehicle_id{process["metadata_domain"]["kendaraan_id"]=json!(id);}if let Some(ref name)=resolved_driver{process["metadata_domain"]["nama_sopir"]=json!(name);}sqlx::query(include_str!("simpan_kedua_process.sql")).bind(id.to_string()).bind(process.to_string()).execute(&mut *tx).await?;
 let answer=json!({"kunci":key,"tersimpan":true,"peringatan":false,"pesan":"Timbangan tersimpan.","tujuan":format!("/timbangan/transaksi/{id}?ok=Timbangan+tersimpan.")});sqlx::query("UPDATE timbangan_kiriman SET jawaban=$2 WHERE kunci=$1").bind(key).bind(answer.to_string()).execute(&mut *tx).await?;
 tx.commit().await?;Ok((StatusCode::OK,answer))
}
