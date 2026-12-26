use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use hmac::{Hmac, Mac};
use laravel::db::sqlx::{self, Row};
use laravel::prelude::*;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sha2::Sha256;
use std::{
    sync::OnceLock,
    time::{SystemTime, UNIX_EPOCH},
};

struct Konfigurasi {
    url: String,
    instance: String,
    company_id: i64,
    ruang_id: String,
    zona: String,
    kunci: Vec<u8>,
}
static KONFIG: OnceLock<Konfigurasi> = OnceLock::new();

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Bukti<T> {
    company_id: i64,
    ruang_id: String,
    actor: i64,
    role: String,
    exp: u64,
    path: String,
    contract: u8,
    params: T,
}
pub fn siapkan() -> Result<(), Box<dyn std::error::Error>> {
    let url = std::env::var("DATABASE_URL")?.replacen("postgresql+asyncpg://", "postgresql://", 1);
    let alamat = url::Url::parse(&url)?;
    assert!(matches!(alamat.scheme(), "postgres" | "postgresql") && alamat.host_str().is_some());
    let company_id = std::env::var("HMU_COMPANY_ID")?.parse::<i64>()?;
    let ruang_id = std::env::var("HMU_RUANG_DATA")?;
    let secret = std::env::var("TERAFLOW_RUST_SECRET")?;
    assert!(company_id > 0 && !ruang_id.is_empty() && secret.len() >= 32);
    KONFIG
        .set(Konfigurasi {
            url,
            instance: std::env::var("TERAFLOW_RUST_INSTANCE")?,
            company_id,
            ruang_id,
            zona: std::env::var("APP_TIMEZONE").unwrap_or("Asia/Jakarta".into()),
            kunci: secret.into_bytes(),
        })
        .map_err(|_| "Konfigurasi berulang")?;
    Ok(())
}

pub async fn readiness() -> Response {
    let capabilities = ["hitung_v1","detail_customer_return_v1","detail_supplier_return_v1","detail_tertaut_v1","second_regular_save_v1","second_regular_draft_v1","second_jasa_draft_v1","second_jasa_save_v1","second_bebas_draft_v1","second_bebas_save_v1","first_bebas_once_save_v1","first_bebas_once_identity_v1","partai_append_save_v1","partai_finish_save_v1","partai_add_finish_save_v1","partai_create_save_v1","partai_create_plain_v1","partai_append_plain_v1","partai_finish_plain_v1","partai_add_finish_plain_v1","partai_create_regular_v2","partai_create_multi_v1","partai_create_finish_v1","partai_create_external_v1","partai_existing_batch_v1","first_regular_incoming_v1","first_regular_plain_v1","first_regular_plain_external_v1","second_regular_plain_external_draft_v1","second_regular_plain_draft_v1","first_regular_external_v1","first_external_queued_identity_v1","first_bebas_plain_once_v1","first_bebas_plain_two_v1","second_bebas_plain_v1","first_jasa_plain_v1","first_transfer_plain_v1","second_jasa_plain_v1","second_transfer_plain_v1","first_return_incoming_plain_v1","first_return_outgoing_plain_v1","second_return_incoming_plain_v1","second_return_outgoing_plain_v1","first_return_outgoing_v1","second_return_outgoing_draft_v1","second_return_outgoing_save_v1","first_return_incoming_v1","second_return_incoming_draft_v1","second_return_incoming_save_v1","first_transfer_manual_v1","first_transfer_identity_v1","first_incoming_jasa_v1","first_bebas_two_save_v1","first_driver_identity_v1","first_new_vehicle_v1","second_transfer_manual_draft_v1","second_transfer_manual_save_v1"]
        .into_iter().map(|name| (name.to_owned(), serde_json::Value::Bool(true)))
        .collect::<serde_json::Map<String, serde_json::Value>>();
    (StatusCode::OK, Json(serde_json::json!({"instance": &KONFIG.get().expect("Startup wajib").instance,
        "contract":1,"capabilities":capabilities}))).into_response()
}

pub(crate) fn instance_cocok(request: &Request) -> bool {
    KONFIG
        .get()
        .is_some_and(|cfg| request.header("x-reader-instance") == Some(cfg.instance.as_str()))
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FilterRiwayat {
    dari: String,
    sampai: String,
    arah: Vec<String>,
    jenis: Option<String>,
    status: Option<String>,
    tiket: Option<String>,
    cari: Option<String>,
    halaman: i64,
    ukuran: i64,
}
#[derive(Serialize)]
struct HalamanRiwayat {
    total: i64,
    halaman: i64,
    ukuran: i64,
    baris: Vec<Baris>,
    master: Vec<Jenis>,
    pemeriksaan: Vec<Pemeriksaan>,
    belum_ada: bool,
}
#[derive(Serialize)]
struct Baris {
    trx: Value,
    supplier_nama: Option<String>,
    pengiriman_ringkasan: Option<String>,
    penimbangan: Vec<Value>,
}
#[derive(Serialize)]
struct Jenis {
    kode: String,
    nama: String,
    status: String,
}
#[derive(Serialize)]
struct Pemeriksaan {
    transaksi_id: i32,
    status: String,
}

pub async fn index(request: Request) -> Response {
    match baca(request).await {
        Ok(data) => (StatusCode::OK, [("cache-control", "no-store")], Json(data)).into_response(),
        Err(status) => (
            status,
            [("cache-control", "no-store")],
            Json(serde_json::json!({"detail":"Pembaca riwayat tidak tersedia."})),
        )
            .into_response(),
    }
}
async fn baca(request: Request) -> Result<HalamanRiwayat, StatusCode> {
    let cfg = KONFIG.get().ok_or(StatusCode::SERVICE_UNAVAILABLE)?;
    let params: FilterRiwayat = bukti(&request, "/timbangan/transaksi")?;
    let f = &params;
    let format = time::format_description::parse_borrowed::<2>("[year]-[month]-[day]")
        .map_err(|_| StatusCode::BAD_REQUEST)?;
    for d in [&f.dari, &f.sampai] {
        time::Date::parse(d, &format).map_err(|_| StatusCode::BAD_REQUEST)?;
        if d == "0001-01-01" || d == "9999-12-31" {
            return Err(StatusCode::BAD_REQUEST);
        }
    }
    if ![10, 20, 50, 100].contains(&f.ukuran) || f.halaman < 1 || f.arah.len() > 2 {
        return Err(StatusCode::BAD_REQUEST);
    }
    tokio::time::timeout(std::time::Duration::from_secs(3), daftar(cfg, f))
        .await
        .map_err(|_| StatusCode::SERVICE_UNAVAILABLE)?
        .map_err(|_| StatusCode::SERVICE_UNAVAILABLE)
}

/// Isi ini benar ditandatangani proses induknya.
pub(crate) fn tanda_cocok(tanda: &str, isi: &str) -> bool {
    let Some(cfg) = KONFIG.get() else { return false };
    let Ok(mut mac) = Hmac::<Sha256>::new_from_slice(&cfg.kunci) else { return false };
    mac.update(isi.as_bytes());
    URL_SAFE_NO_PAD.decode(tanda).is_ok_and(|t| mac.verify_slice(&t).is_ok())
}

pub(crate) fn bukti<T: serde::de::DeserializeOwned>(
    request: &Request,
    path: &str,
) -> Result<T, StatusCode> {
    let cfg = KONFIG.get().ok_or(StatusCode::SERVICE_UNAVAILABLE)?;
    let encoded = request
        .header("x-riwayat-proof")
        .ok_or(StatusCode::FORBIDDEN)?;
    let sig = request
        .header("x-riwayat-signature")
        .ok_or(StatusCode::FORBIDDEN)?;
    if encoded.len() > 16384 || sig.len() > 128 {
        return Err(StatusCode::FORBIDDEN);
    }
    if !tanda_cocok(sig, encoded) {
        return Err(StatusCode::FORBIDDEN);
    }
    let proof: Bukti<T> = serde_json::from_slice(
        &URL_SAFE_NO_PAD
            .decode(encoded)
            .map_err(|_| StatusCode::FORBIDDEN)?,
    )
    .map_err(|_| StatusCode::FORBIDDEN)?;
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| StatusCode::FORBIDDEN)?
        .as_secs();
    if proof.company_id != cfg.company_id
        || proof.ruang_id != cfg.ruang_id
        || proof.actor <= 0
        || !["ADMIN", "SUPERADMIN", "PETUGAS"].contains(&proof.role.as_str())
        || proof.exp < now
        || proof.exp > now + 5
        || proof.path != path
        || proof.contract != 1
    {
        return Err(StatusCode::FORBIDDEN);
    }
    Ok(proof.params)
}

// Existing readers keep their role contract. Rekap additionally requires the
// ADMIN/SUPERADMIN role from the already verified signed proof.
pub(crate) fn bukti_admin<T:serde::de::DeserializeOwned>(request:&Request,path:&str)->Result<T,StatusCode>{
    let params=bukti(request,path)?;
    let raw=URL_SAFE_NO_PAD.decode(request.header("x-riwayat-proof").ok_or(StatusCode::FORBIDDEN)?).map_err(|_|StatusCode::FORBIDDEN)?;
    let signed:serde_json::Value=serde_json::from_slice(&raw).map_err(|_|StatusCode::FORBIDDEN)?;
    if !matches!(signed.get("role").and_then(|v|v.as_str()),Some("ADMIN"|"SUPERADMIN")){return Err(StatusCode::FORBIDDEN);}
    Ok(params)
}

macro_rules! filter_sql {
    ($awal:literal,$akhir:literal) => {concat!($awal,r#"
 WHERE t.tanggal >= $1::text::date AND t.tanggal <= $2::text::date
 AND (cardinality($3::text[])=0 OR t.arah=ANY($3))
 AND ($4::text IS NULL OR t.jenis_kode=$4 OR EXISTS(
   SELECT 1 FROM timbangan_muatan m WHERE m.transaksi_id=t.id AND m.jenis_kode=$4 AND t.arah='KELUAR'))
 AND ($5::text IS NULL OR t.status_kontrol=$5)
 AND ($6::text IS NULL OR t.status_tiket=$6)
 AND ($7::text IS NULL OR t.kode ILIKE $7 OR t.nomor_polisi ILIKE $7 OR t.pihak_nama ILIKE $7
   OR t.pengiriman_snapshot::varchar ILIKE $7 OR t.nama_sopir ILIKE $7
   OR EXISTS(SELECT 1 FROM suppliers s0 WHERE s0.id=t.supplier_id AND s0.nama_supplier ILIKE $7)
   OR EXISTS(SELECT 1 FROM pelanggan p0 WHERE p0.id=t.pelanggan_id AND p0.nama_pelanggan ILIKE $7))
 "#,$akhir)};
}

pub(crate) async fn transaksi() -> Result<sqlx::Transaction<'static, sqlx::Postgres>, sqlx::Error> {
    let cfg = KONFIG.get().expect("Startup wajib");
    // Legacy readers adopt the same bounded Laravel pool; no second pool.
    let pool = laravel::db::default_connection_for::<sqlx::Postgres>()
        .map_err(|e| sqlx::Error::Protocol(e.to_string()))?
        .native_pool()
        .await
        .map_err(|e| sqlx::Error::Protocol(e.to_string()))?;
    let mut tx = pool.begin().await?;
    sqlx::query("SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ ONLY")
        .execute(&mut *tx)
        .await?;
    sqlx::query("SET LOCAL statement_timeout='2000ms'")
        .execute(&mut *tx)
        .await?;
    sqlx::query("SELECT set_config('TimeZone',$1,true)")
        .bind(&cfg.zona)
        .execute(&mut *tx)
        .await?;
    let row = sqlx::query("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'")
        .fetch_one(&mut *tx)
        .await?;
    let metadata: Value = serde_json::from_str(&row.try_get::<String, _>(0)?)
        .map_err(|_| sqlx::Error::Protocol("Metadata ruang tidak sah".into()))?;
    if metadata["company_id"].as_i64() != Some(cfg.company_id)
        || metadata["ruang_id"].as_str() != Some(cfg.ruang_id.as_str())
    {
        return Err(sqlx::Error::Protocol("Ruang database berbeda".into()));
    }
    Ok(tx)
}

async fn daftar(_cfg: &Konfigurasi, f: &FilterRiwayat) -> Result<HalamanRiwayat, sqlx::Error> {
    let mut tx = transaksi().await?;
    let pola = f.cari.as_ref().map(|c| {
        format!(
            "%{}%",
            c.trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))
        )
    });
    let total: i64 = sqlx::query(filter_sql!(
        "SELECT count(t.id) FROM timbangan_transaksi t",
        ""
    ))
    .bind(&f.dari)
    .bind(&f.sampai)
    .bind(&f.arah)
    .bind(&f.jenis)
    .bind(&f.status)
    .bind(&f.tiket)
    .bind(&pola)
    .fetch_one(&mut *tx)
    .await?
    .try_get(0)?;
    let terakhir = if total == 0 {
        1
    } else {
        (total - 1) / f.ukuran + 1
    };
    let halaman = f.halaman.min(terakhir);
    let offset = (halaman - 1) * f.ukuran;
    let mut baris = Vec::new();
    if total > 0 {
        let rows=sqlx::query(filter_sql!("SELECT to_jsonb(t) AS trx,coalesce(s.nama_supplier,p.nama_pelanggan) AS nama FROM timbangan_transaksi t LEFT JOIN suppliers s ON s.id=t.supplier_id LEFT JOIN pelanggan p ON p.id=t.pelanggan_id", " ORDER BY t.tanggal DESC,t.id DESC LIMIT $8 OFFSET $9"))
            .bind(&f.dari).bind(&f.sampai).bind(&f.arah).bind(&f.jenis).bind(&f.status).bind(&f.tiket).bind(&pola).bind(f.ukuran).bind(offset).fetch_all(&mut *tx).await?;
        for row in rows {
            baris.push(Baris {
                trx: row.try_get("trx")?,
                supplier_nama: row.try_get("nama")?,
                pengiriman_ringkasan: None,
                penimbangan: Vec::new(),
            });
        }
    }
    let ids: Vec<i32> = baris
        .iter()
        .map(|b| {
            b.trx["id"]
                .as_i64()
                .and_then(|n| i32::try_from(n).ok())
                .ok_or(sqlx::Error::Protocol("Identitas tiket tidak sah".into()))
        })
        .collect::<Result<_, _>>()?;
    if !ids.is_empty() {
        let steps=sqlx::query("SELECT transaksi_id,to_jsonb(p) AS data FROM timbangan_penimbangan p WHERE transaksi_id=ANY($1) ORDER BY urutan").bind(&ids).fetch_all(&mut *tx).await?;
        for step in steps {
            let id: i32 = step.try_get("transaksi_id")?;
            if let Some(b) = baris
                .iter_mut()
                .find(|b| b.trx["id"].as_i64() == Some(id as i64))
            {
                b.penimbangan.push(step.try_get("data")?);
            }
        }
        let keluar: Vec<i32> = baris
            .iter()
            .filter(|b| {
                b.trx["arah"].as_str() == Some("KELUAR") && !benar(&b.trx["pengiriman_snapshot"])
            })
            .map(|b| b.trx["id"].as_i64().unwrap() as i32)
            .collect();
        // Ringkasan kiriman bersama menurut laporan PadiFlow.
        if !keluar.is_empty() {
            for row in sqlx::query("SELECT transaksi_id AS tid,(rincian->>'penerima')::bigint AS pelanggan,(rincian->>'barang')::bigint AS barang FROM timbangan_klaim WHERE transaksi_id=ANY($1) AND status<>'dilepas' AND pemakai='pengiriman' AND rincian->>'bersama'='true'").bind(&keluar).fetch_all(&mut *tx).await? {
                let id: i32 = row.try_get("tid")?;
                if let Some(b) = baris
                    .iter_mut()
                    .find(|b| b.trx["id"].as_i64() == Some(id as i64))
                {
                    b.pengiriman_ringkasan = Some(format!(
                        "Pengiriman · {} pelanggan · {} baris barang",
                        row.try_get::<i64, _>("pelanggan")?,
                        row.try_get::<i64, _>("barang")?
                    ));
                }
            }
        }
        if !keluar.is_empty()
            && sqlx::query("SELECT to_regclass('kiriman_keluar') IS NOT NULL")
                .fetch_one(&mut *tx)
                .await?
                .try_get::<bool, _>(0)?
        {
            let rows=sqlx::query("SELECT k.timbangan_transaksi_id AS tid,count(DISTINCT o.pelanggan_id) AS pelanggan,count(i.id) AS barang FROM kiriman_keluar k JOIN outgoing_records o ON o.kiriman_id=k.id LEFT JOIN outgoing_items i ON i.outgoing_record_id=o.id WHERE k.timbangan_transaksi_id=ANY($1) AND o.status<>'batal' GROUP BY k.timbangan_transaksi_id").bind(&keluar).fetch_all(&mut *tx).await?;
            for row in rows {
                let id: i32 = row.try_get("tid")?;
                if let Some(b) = baris
                    .iter_mut()
                    .find(|b| b.trx["id"].as_i64() == Some(id as i64))
                {
                    b.pengiriman_ringkasan = Some(format!(
                        "Pengiriman · {} pelanggan · {} baris barang",
                        row.try_get::<i64, _>("pelanggan")?,
                        row.try_get::<i64, _>("barang")?
                    ));
                }
            }
        }
    }
    let mut pemeriksaan = Vec::new();
    if !ids.is_empty() {
        for row in sqlx::query("SELECT transaksi_id,status FROM timbangan_pemeriksaan WHERE transaksi_id=ANY($1) ORDER BY id").bind(&ids).fetch_all(&mut *tx).await? {pemeriksaan.push(Pemeriksaan{transaksi_id:row.try_get(0)?,status:row.try_get(1)?});}
    }
    let lokal = sqlx::query("SELECT kode,nama,status FROM timbangan_jenis ORDER BY urutan,nama")
        .fetch_all(&mut *tx)
        .await?;
    sqlx::query("SELECT pg_advisory_xact_lock_shared(861274003)")
        .execute(&mut *tx)
        .await?;
    let nama = crate::master::nama_master(
        &sqlx::query(
            "SELECT kunci,nilai FROM setelan_pabrik WHERE kunci LIKE 'jenis_hasil_samping:%'",
        )
        .fetch_all(&mut *tx)
        .await?,
        false,
    )?;
    let mut master = Vec::new();
    let mut tertulis = std::collections::HashSet::new();
    for row in lokal {
        let kode: String = row.try_get(0)?;
        tertulis.insert(kode.clone());
        master.push(Jenis {
            nama: nama
                .iter()
                .find(|(k, _)| *k == kode)
                .map(|(_, n)| n.clone())
                .unwrap_or(row.try_get(1)?),
            kode,
            status: row.try_get(2)?,
        });
    }
    for (kode, nama) in nama {
        if !tertulis.contains(&kode) {
            master.push(Jenis {
                kode,
                nama,
                status: "aktif".into(),
            });
        }
    }
    let belum_ada = total == 0
        && sqlx::query("SELECT EXISTS(SELECT 1 FROM timbangan_transaksi LIMIT 1)")
            .fetch_one(&mut *tx)
            .await?
            .try_get::<bool, _>(0)?
            == false;
    tx.commit().await?;
    Ok(HalamanRiwayat {
        total,
        halaman,
        ukuran: f.ukuran,
        baris,
        master,
        pemeriksaan,
        belum_ada,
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

pub(crate) fn url() -> String {
    KONFIG.get().expect("Startup wajib").url.clone()
}
pub(crate) async fn pastikan_ruang() -> laravel::Result<()> {
    use laravel::db::{self, col};
    let cfg = KONFIG.get().expect("Startup wajib");
    let value = db::table("setelan_pabrik")
        .filter(col("kunci").eq("ruang_data_perusahaan"))
        .value::<String>("nilai")
        .await?
        .ok_or_else(|| laravel::Error::msg("Ruang kosong"))?;
    let m: Value =
        serde_json::from_str(&value).map_err(|_| laravel::Error::msg("Ruang tidak sah"))?;
    if m["company_id"].as_i64() != Some(cfg.company_id)
        || m["ruang_id"].as_str() != Some(cfg.ruang_id.as_str())
    {
        return Err(laravel::Error::msg("Ruang berbeda"));
    }
    Ok(())
}
