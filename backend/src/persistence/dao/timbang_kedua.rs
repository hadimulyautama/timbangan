use crate::business::models::timbang_kedua::*;
use laravel::db;
pub async fn read(p:Pilihan,room:RuangTerverifikasi)->laravel::Result<Snapshot>{
 db::transaction(async|tx|{
  tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
  let tenant=tx.query("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'").select_one().await?.ok_or_else(||laravel::Error::msg("Tenant missing"))?;
  let tenant:serde_json::Value=serde_json::from_str(&tenant.try_get::<String>("nilai")?)?;
  if tenant["company_id"].as_i64()!=Some(room.company_id)||tenant["ruang_id"].as_str()!=Some(room.ruang_id.as_str()){return Err(laravel::Error::msg("Tenant changed"))}
  if !super::akses::masih_sah(tx,p.actor.id,&p.actor.role,p.actor.token_version,room.company_id).await?{return Err(laravel::Error::msg("Actor changed"))}
  let row=tx.query(include_str!("timbang_kedua.sql")).bind(p.id).select_one().await?;
  match row{None=>Ok(Snapshot{state:"missing".into(),ticket:None}),Some(row)=>{
   if !row.try_get::<bool>("supported")?{return Ok(Snapshot{state:"native".into(),ticket:None})}
   Ok(Snapshot{state:"form".into(),ticket:Some(serde_json::from_str(&row.try_get::<String>("ticket")?)?)})
  }}
 }).await
}
