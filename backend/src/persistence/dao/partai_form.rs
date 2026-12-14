//! One pooled PG transaction; no cross-application table or write API.
use crate::business::models::partai_form::*;
use laravel::db;
pub const SQL:&str=include_str!("partai_form.sql");
pub async fn baca(p:Parameter,ruang:RuangTerverifikasi)->laravel::Result<Option<DataMentah>>{
 db::transaction(async|tx|{
  tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
  // Explicitly use this transaction, not a global db::table route. Each
  // concurrent request needs only its one already acquired pool connection.
  let room=tx.query("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'").select_one().await?;
  let Some(room)=room else{return Ok(None)};
  let room:serde_json::Value=serde_json::from_str(&room.try_get::<String>("nilai")?).map_err(|_|laravel::Error::msg("Invalid tenant configuration"))?;
  if room["company_id"].as_i64()!=Some(ruang.company_id) || room["ruang_id"].as_str()!=Some(ruang.ruang_id.as_str()){return Ok(None)}
  // The signed Native session is rechecked against the current local profile;
  // Native also performs its canonical linked-account check after this read.
  let row=tx.query("SELECT role,token_version FROM timbangan_akun WHERE id=$1 AND status='aktif'").bind(p.actor.id).select_one().await?;
  let Some(row)=row else{return Ok(None)};
  if row.try_get::<String>("role")?!=p.actor.role || row.try_get::<i32>("token_version")?!=p.actor.token_version {return Ok(None)}
  let row=tx.query(SQL).bind(p.id).select_one().await?;
  let data=match row {
   None=>DataMentah{state:"missing".into(),ticket:None},
   Some(row)=>if row.try_get::<bool>("supported")? {
    DataMentah{state:"partai".into(),ticket:Some(serde_json::from_str(&row.try_get::<String>("ticket")?)?)}
   }else{DataMentah{state:"native".into(),ticket:None}}
  };
  Ok(Some(data))
 }).await
}
