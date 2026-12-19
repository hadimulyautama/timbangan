use laravel::db::sqlx;use laravel::prelude::StatusCode;use serde_json::Value;
pub(crate) async fn unit(p:&Value,c:&Value)->Result<(StatusCode,Value),sqlx::Error>{super::first_weigh::unit(p,c,super::first_weigh::FirstMode::SupplierReturn).await}
