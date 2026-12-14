use serde::{Deserialize,Serialize};
pub use crate::business::models::jasa_form::{Actor,RuangTerverifikasi,Gagal};
#[derive(Clone,Debug,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Parameter{pub actor:Actor,pub id:i32}
#[derive(Clone,Debug,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct Langkah{pub urutan:i32,pub berat_kg:String,pub waktu:Option<String>}
#[derive(Clone,Debug,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct Ticket{
 pub id:i32,pub kode:String,pub jenis_kode:String,pub status_tiket:String,
 pub aturan_snapshot:Option<String>,pub pihak:String,pub total:String,
 pub jumlah_karung:String,pub langkah:Vec<Langkah>,
}
#[derive(Clone,Debug,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct DataMentah{pub state:String,pub ticket:Option<Ticket>}
