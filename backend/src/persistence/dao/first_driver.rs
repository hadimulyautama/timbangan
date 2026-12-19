//! Confirmed alias snapshot and unique new-name registration; no alias writes.
use laravel::db::sqlx::{self,Postgres,Transaction};use serde_json::Value;
pub(crate) struct Prepared{pub name:String,pub key:String,pub create:bool}
fn err(s:&str)->sqlx::Error{sqlx::Error::Protocol(s.into())}
pub(crate) async fn prepare(tx:&mut Transaction<'_,Postgres>,p:&Value)->Result<Option<Prepared>,sqlx::Error>{
 // SHARE conflicts with alias INSERT/UPDATE/DELETE until this short unit commits.
 // The Python gate checks existing privileges; this unit never adds a grant.
 sqlx::query("LOCK TABLE timbangan_sopir_alias IN SHARE MODE").execute(&mut **tx).await?;
 let r=&p["driver_resolution"];let key=r["key"].as_str().ok_or_else(||err("driver key"))?;
 let aliases:String=sqlx::query_scalar("SELECT coalesce(jsonb_agg(to_jsonb(a) ORDER BY kunci_nama),'[]'::jsonb)::text FROM timbangan_sopir_alias a WHERE kunci_nama=$1").bind(key).fetch_one(&mut **tx).await?;
 if serde_json::from_str::<Value>(&aliases).map_err(|_|err("aliases"))?!=p["driver_aliases"]{return Ok(None)}
 let create=r["mode"]=="new";
 if !create{
  let row:Option<String>=sqlx::query_scalar("SELECT to_jsonb(s)::text FROM timbangan_sopir s WHERE id=$1 FOR SHARE").bind(p["driver"]["id"].as_i64().ok_or_else(||err("driver"))?as i32).fetch_optional(&mut **tx).await?;
  let current=row.map(|s|serde_json::from_str::<Value>(&s)).transpose().map_err(|_|err("driver"))?.unwrap_or(Value::Null);
  if current!=p["driver"]{return Ok(None)}
 }
 let name=if create{r["name"].as_str()}else{p["driver"]["nama"].as_str()}.ok_or_else(||err("driver name"))?;
 Ok(Some(Prepared{name:name.to_owned(),key:key.to_owned(),create}))
}
pub(crate) async fn finish(tx:&mut Transaction<'_,Postgres>,p:&Prepared)->Result<String,sqlx::Error>{
 if !p.create{return Ok(p.name.clone())}
 sqlx::query("INSERT INTO timbangan_sopir(nama,kunci_nama) VALUES($1,$2) ON CONFLICT(kunci_nama) DO NOTHING").bind(&p.name).bind(&p.key).execute(&mut **tx).await?;
 sqlx::query_scalar("SELECT nama FROM timbangan_sopir WHERE kunci_nama=$1 FOR SHARE").bind(&p.key).fetch_one(&mut **tx).await
}
