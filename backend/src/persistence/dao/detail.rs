use crate::business::models::detail::Rincian;
use laravel::db;
pub async fn baca(id: i32) -> laravel::Result<Rincian> {
    baca_cakupan(id, false).await
}
pub async fn baca_v2(id: i32) -> laravel::Result<Rincian> {
    baca_cakupan(id, true).await
}
pub async fn baca_v3(id: i32) -> laravel::Result<Rincian> {
    baca_query(id, true, include_str!("detail_v3.sql")).await
}
async fn baca_cakupan(id: i32, truk: bool) -> laravel::Result<Rincian> {
    baca_query(id, truk, include_str!("detail.sql")).await
}
async fn baca_query(id: i32, truk: bool, sql: &'static str) -> laravel::Result<Rincian> {
    db::transaction(async |tx| {
        tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            .statement()
            .await?;
        crate::riwayat::pastikan_ruang().await?;
        let row = tx.query(sql).bind(id).bind(truk).select_one().await?;
        match row {
            None => Ok(Rincian {
                state: "missing".into(),
                ticket: None,
            }),
            Some(r) => {
                let supported: bool = r.try_get("supported")?;
                if !supported {
                    return Ok(Rincian {
                        state: "native".into(),
                        ticket: None,
                    });
                }
                let raw: String = r.try_get("ticket")?;
                Ok(Rincian {
                    state: "detail".into(),
                    ticket: Some(serde_json::from_str(&raw)?),
                })
            }
        }
    })
    .await
}

pub async fn baca_pengiriman(id:i32)->laravel::Result<Rincian>{
    baca_query(id,true,include_str!("detail_pengiriman.sql")).await
}

pub async fn baca_transfer(p:crate::business::models::detail::PilihanTransfer,room:crate::business::models::jasa_form::RuangTerverifikasi)->laravel::Result<Rincian>{
 db::transaction(async|tx|{
  tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
  let tenant=tx.query("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'").select_one().await?.ok_or_else(||laravel::Error::msg("Tenant missing"))?;
  let tenant:serde_json::Value=serde_json::from_str(&tenant.try_get::<String>("nilai")?)?;
  if tenant["company_id"].as_i64()!=Some(room.company_id)||tenant["ruang_id"].as_str()!=Some(room.ruang_id.as_str()){return Err(laravel::Error::msg("Tenant changed"))}
  let actor=tx.query("SELECT role,token_version FROM timbangan_akun WHERE id=$1 AND status='aktif'").bind(p.actor.id).select_one().await?.ok_or_else(||laravel::Error::msg("Actor missing"))?;
  if actor.try_get::<String>("role")?!=p.actor.role||actor.try_get::<i32>("token_version")?!=p.actor.token_version{return Err(laravel::Error::msg("Actor changed"))}
  let row=tx.query(include_str!("detail_transfer.sql")).bind(p.id).select_one().await?;
  match row{None=>Ok(Rincian{state:"missing".into(),ticket:None}),Some(r)=>{
   if !r.try_get::<bool>("supported")?{return Ok(Rincian{state:"native".into(),ticket:None})}
   Ok(Rincian{state:"detail".into(),ticket:Some(serde_json::from_str(&r.try_get::<String>("ticket")?)?)})
  }}
 }).await
}

pub async fn baca_linked(p:crate::business::models::detail::PilihanTertaut,room:crate::business::models::jasa_form::RuangTerverifikasi)->laravel::Result<Rincian>{
 db::transaction(async|tx|{
  tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
  tx.query("SET LOCAL TIME ZONE 'UTC'").statement().await?;
  let tenant=tx.query("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'").select_one().await?.ok_or_else(||laravel::Error::msg("Tenant missing"))?;
  let tenant:serde_json::Value=serde_json::from_str(&tenant.try_get::<String>("nilai")?)?;
  if tenant["company_id"].as_i64()!=Some(room.company_id)||tenant["ruang_id"].as_str()!=Some(room.ruang_id.as_str()){return Err(laravel::Error::msg("Tenant changed"))}
  let actor=tx.query(include_str!("detail_linked_access.sql")).bind(p.actor.id).bind(room.company_id as i32).select_one().await?.ok_or_else(||laravel::Error::msg("Actor missing"))?;
  if actor.try_get::<Option<String>>("effective_role")?.as_deref()!=Some(p.actor.role.as_str())||actor.try_get::<i32>("token_version")?!=p.actor.token_version{return Err(laravel::Error::msg("Actor changed"))}
  let who:String=actor.try_get("who")?;
  let row=tx.query(include_str!("detail_linked.sql")).bind(p.id).bind(room.company_id as i32).select_one().await?;
  match row{None=>Ok(Rincian{state:"missing".into(),ticket:None}),Some(r)=>{
   let mut data:serde_json::Value=serde_json::from_str(&r.try_get::<String>("data")?)?;
   data["actor_info"]=serde_json::from_str(&who)?;
   if p.kind=="supplier_return"{data["supplier_ref"]=serde_json::to_value(r.try_get::<Option<i32>>("supplier_ref")?)?;}
   if p.kind=="customer_return"{data["customer_ref"]=serde_json::to_value(r.try_get::<Option<i32>>("customer_ref")?)?;}
   Ok(Rincian{state:"detail".into(),ticket:Some(data)})
  }}
 }).await
}
