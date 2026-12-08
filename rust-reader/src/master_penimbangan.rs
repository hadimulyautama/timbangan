//! Proyeksi baca master operator. Penulis dan snapshot tiket tetap kanonis.
use laravel::{
    db::sqlx::{self, Row},
    prelude::*,
};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::collections::{BTreeMap, HashSet};

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Aturan {
    kode: String,
    nama: String,
    arah: String,
    acuan: String,
    sumber_tara: String,
    tara_tetap_kg: f64,
    tara_bawaan_kg: f64,
    ambang_jenis: String,
    ambang_nilai: f64,
    ambang_arah: String,
    ambang_investigasi_nilai: Option<f64>,
    rahasia: bool,
    cetak_bukti: bool,
    masa_berlaku_tara_hari: i64,
    boleh_jasa: bool,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Parameter {
    dasar: BTreeMap<String, Aturan>,
}
#[derive(Serialize)]
struct Master {
    contract: u8,
    semua: Vec<Value>,
    aktif: Vec<Value>,
    pilihan: BTreeMap<String, Vec<String>>,
    jasa: Vec<String>,
    aturan: BTreeMap<String, Aturan>,
    tara: BTreeMap<String, f64>,
}
fn galat() -> sqlx::Error {
    sqlx::Error::Protocol("Master perlu pembaca kanonis".into())
}
fn teks(row: &Value, key: &str) -> Result<String, sqlx::Error> {
    row[key].as_str().map(str::to_owned).ok_or_else(galat)
}
fn angka(row: &Value, key: &str) -> Result<f64, sqlx::Error> {
    if row[key].is_null() {
        return Ok(0.0);
    }
    row[key]
        .as_f64()
        .filter(|v| v.is_finite())
        .ok_or_else(galat)
}
fn dari_baris(row: &Value) -> Result<Aturan, sqlx::Error> {
    Ok(Aturan {
        kode: teks(row, "kode")?,
        nama: teks(row, "nama")?,
        arah: teks(row, "arah")?,
        acuan: teks(row, "acuan")?,
        sumber_tara: teks(row, "sumber_tara")?,
        tara_tetap_kg: angka(row, "tara_tetap_kg")?,
        tara_bawaan_kg: angka(row, "tara_bawaan_kg")?,
        ambang_jenis: teks(row, "ambang_jenis")?,
        ambang_nilai: angka(row, "ambang_nilai")?,
        ambang_arah: teks(row, "ambang_arah")?,
        ambang_investigasi_nilai: if row["ambang_investigasi_nilai"].is_null() {
            None
        } else {
            Some(angka(row, "ambang_investigasi_nilai")?)
        },
        rahasia: row["rahasia"].as_bool().ok_or_else(galat)?,
        cetak_bukti: row["cetak_bukti"].as_bool().ok_or_else(galat)?,
        masa_berlaku_tara_hari: row["masa_berlaku_tara_hari"]
            .as_i64()
            .filter(|v| *v != 0)
            .unwrap_or(90),
        boleh_jasa: row["boleh_jasa"].as_bool().ok_or_else(galat)?,
    })
}
fn benar(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(v) => *v,
        Value::String(v) => !v.is_empty(),
        Value::Array(v) => !v.is_empty(),
        Value::Object(v) => !v.is_empty(),
        Value::Number(v) => v.as_f64() != Some(0.0),
    }
}
fn pasang(rows: &mut Vec<Aturan>, rule: Aturan) {
    if let Some(old) = rows.iter_mut().find(|r| r.kode == rule.kode) {
        *old = rule;
    } else {
        rows.push(rule);
    }
}
fn bersama(
    rows: &[(String, String)],
    dasar: &BTreeMap<String, Aturan>,
    aktif: bool,
) -> Result<Vec<Aturan>, sqlx::Error> {
    let mut hasil = Vec::new();
    for (key, raw) in rows {
        // JSON nonkanonis memakai seluruh native, bukan proyeksi setengah jadi.
        let value: Value = serde_json::from_str(raw).map_err(|_| galat())?;
        let Some(obj) = value.as_object() else {
            continue;
        };
        let kode = match obj.get("kode") {
            None => "",
            Some(Value::String(s)) => s,
            _ => return Err(galat()),
        };
        let legacy: &[&str] = match kode {
            "broken" => &["BROKEN", "BROKEN_MASUK"],
            "menir" => &["MENIR"],
            "bekatul" => &["BEKATUL"],
            "reject" => &["REJECT"],
            _ => &[],
        };
        let dinamis = kode.len() == 18
            && kode.starts_with("hs_")
            && kode.as_bytes()[3..]
                .iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b));
        let Some(nama) = obj.get("nama").and_then(Value::as_str) else {
            continue;
        };
        let bentuk = obj.get("bentuk").and_then(Value::as_str);
        if (legacy.is_empty() && !dinamis)
            || *key != format!("jenis_hasil_samping:{kode}")
            || nama
                .trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))
                .is_empty()
            || !matches!(bentuk, Some("karung" | "curah"))
            || aktif && !benar(&value["aktif"])
        {
            continue;
        }
        for code in legacy {
            let mut rule = dasar.get(*code).ok_or_else(galat)?.clone();
            rule.nama = nama.into();
            pasang(&mut hasil, rule);
        }
        if kode == "broken" {
            continue;
        }
        let suffixes: &[(&str, &str)] = if dinamis {
            &[("", "BROKEN"), ("_MASUK", "BROKEN_MASUK")]
        } else {
            &[("_MASUK", "BROKEN_MASUK")]
        };
        for (suffix, base) in suffixes {
            let mut rule = dasar.get(*base).ok_or_else(galat)?.clone();
            rule.kode = format!("{}{suffix}", kode.to_uppercase());
            rule.nama = nama.into();
            rule.boleh_jasa = !suffix.is_empty();
            if bentuk == Some("curah") {
                rule.sumber_tara = "MANUAL".into();
                rule.tara_tetap_kg = 0.0;
                rule.tara_bawaan_kg = 0.0;
                rule.ambang_jenis = "TIDAK_ADA".into();
                rule.ambang_nilai = 0.0;
            }
            pasang(&mut hasil, rule);
        }
    }
    Ok(hasil)
}
fn model(rule: &Aturan, source: Option<&Value>) -> Result<Value, sqlx::Error> {
    let mut row = serde_json::to_value(rule).map_err(|_| galat())?;
    row["id"] = source.map(|s| s["id"].clone()).unwrap_or(Value::Null);
    row["status"] = source
        .map(|s| s["status"].clone())
        .unwrap_or(json!("aktif"));
    row["urutan"] = source.map(|s| s["urutan"].clone()).unwrap_or(json!(10000));
    for key in ["catatan", "created_at", "updated_at"] {
        row[key] = Value::Null;
    }
    Ok(row)
}
fn daftar(
    lokal: &[Value],
    shared: &[Aturan],
    tambahan: &[Aturan],
    aktif: bool,
) -> Result<Vec<Value>, sqlx::Error> {
    let tertulis: HashSet<&str> = lokal
        .iter()
        .map(|r| r["kode"].as_str().ok_or_else(galat))
        .collect::<Result<_, _>>()?;
    let mut rows = Vec::new();
    for row in lokal {
        if aktif && row["status"].as_str() != Some("aktif") {
            continue;
        }
        let code = teks(row, "kode")?;
        if let Some(master) = shared.iter().find(|r| r.kode == code) {
            let mut rule = dari_baris(row)?;
            rule.nama = master.nama.clone();
            rows.push(model(&rule, Some(row))?);
        } else {
            rows.push(row.clone());
        }
    }
    for rule in tambahan {
        if !tertulis.contains(rule.kode.as_str()) {
            rows.push(model(rule, None)?);
        }
    }
    Ok(rows)
}
fn proyeksi(
    lokal: &[Value],
    settings: &[(String, String)],
    dasar: &BTreeMap<String, Aturan>,
) -> Result<Master, sqlx::Error> {
    // Fallback kosong tetap milik logic.JENIS_PETA kanonis; jangan membuat seed kedua.
    if lokal.is_empty() {
        return Err(galat());
    }
    let shared = bersama(settings, dasar, false)?;
    let tambahan = bersama(settings, dasar, true)?;
    let semua = daftar(lokal, &shared, &shared, false)?;
    let aktif = daftar(lokal, &shared, &tambahan, true)?;
    let mut aturan: BTreeMap<String, Aturan> = lokal
        .iter()
        .map(|r| dari_baris(r).map(|a| (a.kode.clone(), a)))
        .collect::<Result<_, _>>()?;
    for rule in shared {
        if let Some(old) = aturan.get_mut(&rule.kode) {
            old.nama = rule.nama;
        } else {
            aturan.insert(rule.kode.clone(), rule);
        }
    }
    let mut pilihan = BTreeMap::new();
    for arah in [
        "MASUK",
        "KELUAR",
        "BEBAS",
        "TRANSFER",
        "RETUR_MASUK",
        "RETUR_KELUAR",
    ] {
        pilihan.insert(
            arah.into(),
            aktif
                .iter()
                .filter(|r| r["arah"] == arah || r["arah"] == "BEBAS")
                .map(|r| teks(r, "kode"))
                .collect::<Result<_, _>>()?,
        );
    }
    let jasa = aktif
        .iter()
        .filter(|r| r["arah"] == "MASUK" && r["boleh_jasa"] == true)
        .map(|r| teks(r, "kode"))
        .collect::<Result<_, _>>()?;
    let tara = aturan
        .iter()
        .map(|(k, a)| {
            (
                k.clone(),
                match a.sumber_tara.as_str() {
                    "TETAP" => a.tara_tetap_kg,
                    "SAMPLING" => a.tara_bawaan_kg,
                    _ => 0.0,
                },
            )
        })
        .collect();
    Ok(Master {
        contract: 1,
        semua,
        aktif,
        pilihan,
        jasa,
        aturan,
        tara,
    })
}
async fn baca(params: Parameter) -> Result<Master, sqlx::Error> {
    let keys: [&str; 5] = ["BEKATUL", "BROKEN", "BROKEN_MASUK", "MENIR", "REJECT"];
    if params.dasar.len() != 5
        || keys
            .iter()
            .any(|k| params.dasar.get(*k).is_none_or(|a| a.kode != *k))
    {
        return Err(galat());
    }
    let mut tx = crate::riwayat::transaksi().await?;
    sqlx::query("SELECT pg_advisory_xact_lock_shared(861274003)")
        .execute(&mut *tx)
        .await?;
    // Satu statement memberi satu snapshot metadata yang sudah commit:
    // aturan lokal dan nama bersama tidak tercampur oleh koreksi bersamaan.
    let row = sqlx::query(
        r#"SELECT
      (SELECT coalesce(jsonb_agg(x.data),'[]'::jsonb) FROM
        (SELECT to_jsonb(j) AS data FROM (SELECT id,kode,nama,urutan,arah,acuan,
         sumber_tara,tara_tetap_kg,tara_bawaan_kg,ambang_jenis,ambang_nilai,ambang_arah,
         ambang_investigasi_nilai,rahasia,cetak_bukti,masa_berlaku_tara_hari,boleh_jasa,
         status,catatan,created_at,updated_at FROM timbangan_jenis ORDER BY urutan,nama) j) x) AS lokal,
      (SELECT coalesce(jsonb_agg(jsonb_build_array(kunci,nilai)),'[]'::jsonb)
        FROM setelan_pabrik WHERE kunci LIKE 'jenis_hasil_samping:%') AS bersama"#,
    )
    .fetch_one(&mut *tx)
    .await?;
    let local_value: Value = row.try_get("lokal")?;
    let lokal = local_value.as_array().ok_or_else(galat)?;
    let setting_value: Value = row.try_get("bersama")?;
    let settings = setting_value
        .as_array()
        .ok_or_else(galat)?
        .iter()
        .map(|v| {
            let a = v.as_array().ok_or_else(galat)?;
            if a.len() != 2 {
                return Err(galat());
            }
            Ok((
                a[0].as_str().ok_or_else(galat)?.to_owned(),
                a[1].as_str().ok_or_else(galat)?.to_owned(),
            ))
        })
        .collect::<Result<Vec<(String, String)>, sqlx::Error>>()?;
    let result = proyeksi(&lokal, &settings, &params.dasar)?;
    tx.commit().await?;
    Ok(result)
}
pub async fn index(request: Request) -> Response {
    let params = match crate::riwayat::bukti::<Parameter>(&request, "/timbangan/master-penimbangan")
    {
        Ok(p) => p,
        Err(s) => return s.into_response(),
    };
    match tokio::time::timeout(std::time::Duration::from_secs(3), baca(params)).await {
        Ok(Ok(data)) => {
            (StatusCode::OK, [("cache-control", "no-store")], Json(data)).into_response()
        }
        _ => (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(json!({"detail":"Master memakai pembaca kanonis."})),
        )
            .into_response(),
    }
}
pub async fn kesiapan(request: Request) -> Response {
    if !crate::riwayat::instance_cocok(&request) {
        return StatusCode::FORBIDDEN.into_response();
    }
    let hasil = async {
        let mut tx = crate::riwayat::transaksi().await?;
        let ro: String = sqlx::query_scalar("SHOW transaction_read_only")
            .fetch_one(&mut *tx)
            .await?;
        tx.commit().await?;
        Ok::<_, sqlx::Error>(ro)
    };
    match tokio::time::timeout(std::time::Duration::from_secs(3),hasil).await {
        Ok(Ok(ro)) if ro=="on"=>(StatusCode::OK,Json(json!({"reader":"laravel-rust-master-penimbangan","read_only":true,"pool_max":2,"contract":1}))).into_response(),
        _=>StatusCode::SERVICE_UNAVAILABLE.into_response(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn dasar() -> BTreeMap<String, Aturan> {
        ["BROKEN", "BROKEN_MASUK", "MENIR", "BEKATUL", "REJECT"]
            .iter()
            .map(|k| {
                let masuk = *k == "BROKEN_MASUK";
                let a = Aturan {
                    kode: (*k).into(),
                    nama: (*k).into(),
                    arah: if masuk { "MASUK" } else { "KELUAR" }.into(),
                    acuan: "NOTA".into(),
                    sumber_tara: "TETAP".into(),
                    tara_tetap_kg: 0.25,
                    tara_bawaan_kg: 0.375,
                    ambang_jenis: "PER_KARUNG".into(),
                    ambang_nilai: 1.5,
                    ambang_arah: "SIMETRIS".into(),
                    ambang_investigasi_nilai: None,
                    rahasia: true,
                    cetak_bukti: false,
                    masa_berlaku_tara_hari: 90,
                    boleh_jasa: masuk,
                };
                ((*k).into(), a)
            })
            .collect()
    }
    fn lokal(d: &BTreeMap<String, Aturan>) -> Vec<Value> {
        let mut a = d["BROKEN"].clone();
        a.nama = "Nama lokal".into();
        a.tara_tetap_kg = 3.125;
        let mut row = model(&a, None).unwrap();
        row["id"] = json!(7);
        row["urutan"] = json!(10);
        row["catatan"] = json!("catatan lokal");
        vec![row]
    }
    #[test]
    fn nama_bersama_tidak_menimpa_aturan_atau_tara_lokal() {
        let d = dasar();
        let rows = lokal(&d);
        let s = vec![(
            "jenis_hasil_samping:broken".into(),
            r#"{"kode":"broken","nama":"Baru & <aman>","aktif":false,"bentuk":"curah"}"#.into(),
        )];
        let p = proyeksi(&rows, &s, &d).unwrap();
        assert_eq!(p.aturan["BROKEN"].nama, "Baru & <aman>");
        assert_eq!(p.aturan["BROKEN"].tara_tetap_kg, 3.125);
        assert_eq!(p.tara["BROKEN"], 3.125);
        assert_eq!(p.aktif[0]["id"], 7);
        assert!(p.aktif[0]["catatan"].is_null());
        assert_eq!(p.pilihan["KELUAR"], vec!["BROKEN"]);
    }
    #[test]
    fn virtual_curah_aktif_arsip_dan_jasa_tetap_terpisah() {
        let d = dasar();
        let rows = lokal(&d);
        let make = |active: bool| {
            vec![("jenis_hasil_samping:hs_0123456789abcde".into(),json!({"kode":"hs_0123456789abcde","nama":"Samping", "aktif":active,"bentuk":"curah"}).to_string())]
        };
        let p = proyeksi(&rows, &make(true), &d).unwrap();
        assert_eq!(p.semua.len(), 3);
        assert_eq!(p.aktif.len(), 3);
        let k = "HS_0123456789ABCDE_MASUK";
        assert_eq!(p.jasa, vec![k]);
        assert_eq!(p.aturan[k].sumber_tara, "MANUAL");
        assert_eq!(p.tara[k], 0.0);
        assert_eq!(p.aturan[k].ambang_nilai, 0.0);
        let p = proyeksi(&rows, &make(false), &d).unwrap();
        assert_eq!(p.semua.len(), 3);
        assert_eq!(p.aktif.len(), 1);
        assert!(p.jasa.is_empty());
        assert!(p.aturan.contains_key(k));
    }
    #[test]
    fn tidak_menghasilkan_katalog_kosong_atau_parsial_saat_tidak_didukung() {
        let d = dasar();
        assert!(proyeksi(&[], &[], &d).is_err());
        assert!(
            proyeksi(
                &lokal(&d),
                &[("jenis_hasil_samping:broken".into(), "{rusak".into())],
                &d
            )
            .is_err()
        );
    }
}
