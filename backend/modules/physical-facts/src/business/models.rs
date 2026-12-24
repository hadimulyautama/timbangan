use serde::{Deserialize, Serialize};

pub const CONTRACT: &str = "hmu.flow.physical.v1-draft.1";
fn required_option<'de, D, T>(d: D) -> Result<Option<T>, D::Error>
where
    D: serde::Deserializer<'de>,
    T: Deserialize<'de>,
{
    Option::<T>::deserialize(d)
}

pub const MAX_G: u64 = 99_999_999_999_999;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Scope {
    /// Namespace milik pemilik fakta, bukan ID perusahaan yang disamakan antarapp.
    pub issuer_instance: String,
    pub company_ref: String,
    pub room_ref: String,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EntityRef {
    pub namespace: String,
    pub instance: String,
    pub key: String,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Actor {
    Human {
        subject: EntityRef,
    },
    Service {
        subject: EntityRef,
    },
    /// Hanya catatan historis tanpa aktor yang dapat dipastikan.
    LegacyUnknown {},
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Stage {
    Open,
    Provisional,
    Final,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Family {
    Incoming,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Mode {
    TwoReading,
    Partai,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ObservationRole {
    First,
    Second,
    Partai,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Observation {
    pub id: String,
    pub role: ObservationRole,
    /// Gram dari bacaan tersimpan Numeric(14,3), bukan pembulatan ulang alat.
    pub mass_g: u64,
    /// Null dipertahankan untuk waktu sistem historis yang memang tidak ada.
    #[serde(deserialize_with = "required_option")]
    pub recorded_at_ms: Option<i64>,
    pub actor: Actor,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ResultSnapshot {
    /// Semua kolom resmi disalin masing-masing. Jangan hitung ulang dari kolom
    /// yang sudah dibulatkan: 10000,13,9988 adalah tuple sah.
    pub bridge_net_g: u64,
    pub tare_total_g: u64,
    pub goods_net_g: u64,
    #[serde(deserialize_with = "required_option")]
    pub reference_g: Option<u64>,
    #[serde(deserialize_with = "required_option")]
    pub difference_g: Option<i64>,
    pub calculation_ref: String,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PhysicalFact {
    pub contract: String,
    pub family: Family,
    pub scope: Scope,
    pub ticket: EntityRef,
    /// Nomor resmi yang sudah disimpan pemilik. Modul ini tidak menjatah nomor.
    pub ticket_number: String,
    /// Null untuk siklus historis yang belum memiliki pemetaan otoritatif.
    #[serde(deserialize_with = "required_option")]
    pub physical_cycle_ref: Option<String>,
    pub event_id: String,
    pub version: String,
    pub sequence: u64,
    #[serde(deserialize_with = "required_option")]
    pub predecessor: Option<String>,
    pub published_at_ms: i64,
    pub actor: Actor,
    pub stage: Stage,
    pub mode: Mode,
    pub observations: Vec<Observation>,
    /// Dua kali: first lalu second. Partai: baris yang dipakai, bukan dedup bobot.
    pub selected_observation_ids: Vec<String>,
    #[serde(deserialize_with = "required_option")]
    pub result: Option<ResultSnapshot>,
    #[serde(deserialize_with = "required_option")]
    pub correction_reason: Option<String>,
}
