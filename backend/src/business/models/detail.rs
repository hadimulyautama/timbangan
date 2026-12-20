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

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PilihanTransfer { pub id:i32, pub actor:crate::business::models::jasa_form::Actor }

#[derive(Debug,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PilihanTertaut {pub id:i32,pub kind:String,pub actor:crate::business::models::jasa_form::Actor}
