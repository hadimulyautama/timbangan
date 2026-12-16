use serde::Deserialize;
pub use crate::business::models::detail::{Rincian as Snapshot,Gagal};
pub use crate::business::models::jasa_form::{Actor,RuangTerverifikasi};
#[derive(Debug,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pilihan{pub id:i32,pub actor:Actor}
