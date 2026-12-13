//! Internal projection of existing first-weigh form data, never a writer.
use serde::{Deserialize, Serialize};
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Actor { pub id:i32, pub role:String, pub token_version:i32 }
/// Only built from an envelope AFTER the shared HMAC verifier accepted it.
/// Not deserializable from client params or environment fallback.
#[derive(Clone, Debug)]
pub struct RuangTerverifikasi { pub(crate) company_id:i64, pub(crate) ruang_id:String }
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Parameter { pub actor:Actor, pub batas_hari:String, pub kode_prefix:String }
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct KendaraanSejarah { pub id:i32, pub nomor_polisi:String, pub nama_sopir:Option<String>, pub tanggal:String }
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct KendaraanMaster { pub nomor_polisi:String }
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Sopir { pub id:i32, pub nama:String }
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Alias { pub sopir_id:i32, pub nama:String }
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct DataMentah {
 pub contract:u8,
 pub jenis:Option<serde_json::Value>,
 pub kendaraan_sejarah:Vec<KendaraanSejarah>,
 pub kendaraan_master:Vec<KendaraanMaster>,
 pub sopir:Vec<Sopir>,
 pub aliases:Vec<Alias>,
 pub nomor_terpakai:Vec<String>,
}
#[derive(Debug,PartialEq)]
pub enum Gagal { Akses, Parameter, TidakDidukung, Pembacaan }
