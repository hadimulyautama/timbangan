use serde::{Deserialize, Serialize};
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pilihan {}
#[derive(Debug)]
pub struct Profil { pub nama:String, pub username:String, pub tertaut:bool, pub perangkat_kode:Option<String>, pub terakhir_login:Option<String> }
#[derive(Debug,Serialize)]
pub struct Jawaban { pub akun:String, pub nama:String, pub username:String, pub role:String, pub peran:String, pub tertaut:bool, pub profil_bisa_diubah:bool, pub perangkat_kode:Option<String>, pub terakhir_login:Option<String> }
#[derive(Debug)]
pub enum Gagal { Akses, Pembacaan }
