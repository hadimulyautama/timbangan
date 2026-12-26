//! Masukan dan hasil satu hitungan timbang.
use serde::{Deserialize, Deserializer, Serialize};

/// Angka dikirim sebagai teks: pembaca JSON boleh meleset satu bit terakhir,
/// dan satu bit cukup untuk memindahkan angka di batas pembulatan.
fn angka<'de, D: Deserializer<'de>>(d: D) -> Result<f64, D::Error> {
    String::deserialize(d)?.parse().map_err(serde::de::Error::custom)
}
fn angka_opsional<'de, D: Deserializer<'de>>(d: D) -> Result<Option<f64>, D::Error> {
    Option::<String>::deserialize(d)?
        .map(|s| s.parse().map_err(serde::de::Error::custom))
        .transpose()
}

/// Bagian aturan komoditas yang menentukan hitungan; isinya dari salinan di tiket.
#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Aturan {
    pub arah: String,
    pub acuan: String,
    pub ambang_jenis: String,
    pub ambang_arah: String,
    #[serde(deserialize_with = "angka")]
    pub ambang_nilai: f64,
    #[serde(deserialize_with = "angka_opsional")]
    pub ambang_investigasi_nilai: Option<f64>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Muatan {
    pub jumlah_karung: i64,
    #[serde(deserialize_with = "angka")]
    pub tara_per_karung_kg: f64,
    #[serde(deserialize_with = "angka")]
    pub berat_acuan_kg: f64,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Timbangan {
    pub aturan: Aturan,
    #[serde(deserialize_with = "angka")]
    pub berat_bermuatan_kg: f64,
    /// `None` pada timbang sekali dan partai.
    #[serde(deserialize_with = "angka_opsional")]
    pub berat_kosong_kg: Option<f64>,
    pub muatan: Vec<Muatan>,
    #[serde(deserialize_with = "angka")]
    pub tara_lain_kg: f64,
    /// `inf` berarti tanpa batas: jumlah partai boleh melampaui sekali angkat.
    #[serde(deserialize_with = "angka")]
    pub kapasitas_kg: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Hasil {
    pub berat_bermuatan_kg: f64,
    pub berat_kosong_kg: f64,
    pub netto_timbangan_kg: f64,
    pub jumlah_karung: i64,
    pub total_tara_kg: f64,
    pub berat_barang_kg: f64,
    pub berat_acuan_kg: f64,
    pub selisih_kg: f64,
    pub selisih_persen: f64,
    pub batas_bawah_kg: Option<f64>,
    pub batas_atas_kg: Option<f64>,
    pub status: &'static str,
    pub keterangan: String,
}
