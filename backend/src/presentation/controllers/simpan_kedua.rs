//! One PostgreSQL write unit. Existing readers remain READ ONLY by default.
use serde_json::{Value, json};
use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use sha2::{Digest,Sha256};
use laravel::prelude::*;

const PATH: &str = "/timbangan/tiket/simpan-kedua-reguler";
#[laravel::input]
struct Wire { payload: String }
#[derive(serde::Deserialize)]
struct Permit { actor:i32, role:String, digest:String }
fn reply(status:StatusCode,data:Value)->Response{(status,[("cache-control","no-store")],Json(data)).into_response()}
fn reject(status:StatusCode,message:&str)->Response{reply(status,json!({"tersimpan":false,"pesan":message}))}
fn canonical_key(s:&str)->bool{s.len()==36 && s.bytes().enumerate().all(|(i,c)|if [8,13,18,23].contains(&i){c==b'-'}else{c.is_ascii_digit()||(b'a'..=b'f').contains(&c)})}

pub async fn save(request:Request)->Response{
 let permit=match crate::riwayat::bukti::<Permit>(&request,PATH){Ok(p)=>p,Err(s)=>return reject(s,"Sesi penulis tidak sah.")};
 let wire=match request.json::<Wire>(){Ok(p)=>p,Err(_)=>return reject(StatusCode::UNPROCESSABLE_ENTITY,"Rencana tidak sah.")};
 if wire.payload.len()>131072 || format!("{:x}",Sha256::digest(wire.payload.as_bytes()))!=permit.digest{return reject(StatusCode::FORBIDDEN,"Sidik rencana berubah.")}
 let plan:Value=match serde_json::from_str(&wire.payload){Ok(p)=>p,Err(_)=>return reject(StatusCode::UNPROCESSABLE_ENTITY,"Rencana tidak sah.")};
 let signed:Value=match request.header("x-riwayat-proof").and_then(|p|URL_SAFE_NO_PAD.decode(p).ok()).and_then(|p|serde_json::from_slice(&p).ok()){Some(v)=>v,None=>return reject(StatusCode::FORBIDDEN,"Sesi tidak sah.")};
 if plan["actor"].as_i64()!=Some(permit.actor.into())||plan["role"]!=permit.role||signed["actor"]!=permit.actor||signed["role"]!=permit.role||!canonical_key(plan["key"].as_str().unwrap_or("")){return reject(StatusCode::FORBIDDEN,"Identitas penulis berbeda.")}
 let Some(operation)=crate::business::models::simpan_kedua::Operation::parse(&plan)else{return reject(StatusCode::UNPROCESSABLE_ENTITY,"Mode penulisan tidak sah.")};
 match crate::persistence::dao::simpan_kedua::unit(&plan,&signed,operation).await{
  Ok((status,data))=>reply(status,data),
  Err(_)=>reject(StatusCode::SERVICE_UNAVAILABLE,"Server belum mengonfirmasi penyimpanan. Gunakan status/replay dengan kunci yang sama."),
 }
}

#[cfg(test)] mod tests{use super::*;#[test]fn uuid_is_stable(){assert!(canonical_key("00000000-0000-4000-8000-000000000001"));assert!(!canonical_key("not-a-key"));assert!(!canonical_key("00000000-0000-4000-8000-00000000000A"));}}
