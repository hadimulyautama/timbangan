//! Incoming first-weigh compatibility entry; one shared SQL unit.
use laravel::db::sqlx;use laravel::prelude::StatusCode;use serde_json::Value;
pub(crate) async fn unit(p:&Value,claims:&Value)->Result<(StatusCode,Value),sqlx::Error>{super::first_weigh::unit(p,claims,super::first_weigh::FirstMode::Incoming).await}
