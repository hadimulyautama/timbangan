use serde::{Deserialize, Serialize};
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pilihan {
    pub id: i32,
}
#[derive(Debug, Serialize)]
pub struct Rincian {
    pub state: String,
    pub ticket: Option<serde_json::Value>,
}
#[derive(Debug)]
pub enum Gagal {
    Akses,
    Pilihan,
    Pembacaan,
}
