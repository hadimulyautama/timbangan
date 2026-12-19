use serde_json::Value;use laravel::prelude::StatusCode;use laravel::db::sqlx;
pub(crate) async fn unit(p:&Value,claims:&Value)->Result<(StatusCode,Value),sqlx::Error>{super::first_weigh::unit(p,claims,super::first_weigh::FirstMode::IncomingJasa).await}
