use laravel::db::sqlx::{self, Row, postgres::PgRow};
use serde_json::Value;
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
pub fn nama_master(rows: &[PgRow], aktif_saja: bool) -> Result<Vec<(String, String)>, sqlx::Error> {
    let mut hasil: Vec<(String, String)> = Vec::new();
    for row in rows {
        let key: String = row.try_get(0)?;
        let value: Value = serde_json::from_str(&row.try_get::<String, _>(1)?)
            .map_err(|_| sqlx::Error::Protocol("Format master perlu pembaca native".into()))?;
        let Some(object) = value.as_object() else {
            continue;
        };
        let kode = match object.get("kode") {
            None => "",
            Some(Value::String(k)) => k,
            _ => {
                return Err(sqlx::Error::Protocol(
                    "Kode master perlu pembaca native".into(),
                ));
            }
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
        let Some(nama) = object.get("nama").and_then(|v| v.as_str()) else {
            continue;
        };
        if (legacy.is_empty() && !dinamis)
            || key != format!("jenis_hasil_samping:{kode}")
            || nama
                .trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))
                .is_empty()
            || !matches!(
                object.get("bentuk").and_then(|v| v.as_str()),
                Some("karung" | "curah")
            )
            || (aktif_saja && !benar(&value["aktif"]))
        {
            continue;
        }
        let mut codes: Vec<String> = legacy.iter().map(|s| s.to_string()).collect();
        if kode != "broken" {
            if dinamis {
                codes.push(kode.to_uppercase());
            }
            codes.push(format!("{}_MASUK", kode.to_uppercase()));
        }
        for code in codes {
            if let Some((_, n)) = hasil.iter_mut().find(|(k, _)| *k == code) {
                *n = nama.into();
            } else {
                hasil.push((code, nama.into()));
            }
        }
    }
    Ok(hasil)
}
