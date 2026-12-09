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
