use laravel::{
    db::sqlx::{self, Row},
    prelude::*,
};
use serde::Serialize;
#[derive(Serialize)]
struct Kelompok {
    judul: &'static str,
    isi: Vec<String>,
}
pub async fn index(request: Request) -> Response {
    if crate::riwayat::bukti::<()>(&request, "/timbangan/acuan").is_err() {
        return (
            StatusCode::FORBIDDEN,
            Json(serde_json::json!({"detail":"Akses tidak tersedia."})),
        )
            .into_response();
    }
    match tokio::time::timeout(std::time::Duration::from_secs(3), daftar()).await {
        Ok(Ok(data)) => {
            (StatusCode::OK, [("cache-control", "no-store")], Json(data)).into_response()
        }
        _ => (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(serde_json::json!({"detail":"Acuan belum tersedia."})),
        )
            .into_response(),
    }
}
async fn daftar() -> Result<Vec<Kelompok>, sqlx::Error> {
    let mut tx = crate::riwayat::transaksi().await?;
    let pemasok=sqlx::query_scalar::<_,String>("SELECT nama_supplier FROM suppliers WHERE deleted_at IS NULL AND status<>'nonaktif' ORDER BY nama_supplier").fetch_all(&mut *tx).await?;
    let pelanggan = sqlx::query_scalar::<_, String>(
        "SELECT nama_pelanggan FROM pelanggan WHERE deleted_at IS NULL ORDER BY nama_pelanggan",
    )
    .fetch_all(&mut *tx)
    .await?;
    let lokal = sqlx::query("SELECT kode,nama,status FROM timbangan_jenis ORDER BY urutan,nama")
        .fetch_all(&mut *tx)
        .await?;
    sqlx::query("SELECT pg_advisory_xact_lock_shared(861274003)")
        .execute(&mut *tx)
        .await?;
    let rows = sqlx::query(
        "SELECT kunci,nilai FROM setelan_pabrik WHERE kunci LIKE 'jenis_hasil_samping:%'",
    )
    .fetch_all(&mut *tx)
    .await?;
    let semua = crate::master::nama_master(&rows, false)?;
    let tambahan = crate::master::nama_master(&rows, true)?;
    let mut jenis = Vec::new();
    let mut tertulis = std::collections::HashSet::new();
    for r in lokal {
        let kode: String = r.try_get("kode")?;
        tertulis.insert(kode.clone());
        if r.try_get::<String, _>("status")? != "aktif" {
            continue;
        }
        jenis.push(
            semua
                .iter()
                .find(|(k, _)| *k == kode)
                .map(|(_, n)| n.clone())
                .unwrap_or(r.try_get("nama")?),
        );
    }
    for (kode, nama) in tambahan {
        if !tertulis.contains(&kode) {
            jenis.push(nama);
        }
    }
    let kendaraan = sqlx::query_scalar::<_, String>(
        "SELECT nomor_polisi FROM timbangan_kendaraan WHERE status='aktif' ORDER BY nomor_polisi",
    )
    .fetch_all(&mut *tx)
    .await?;
    tx.commit().await?;
    Ok(vec![
        Kelompok {
            judul: "Pemasok",
            isi: pemasok,
        },
        Kelompok {
            judul: "Pelanggan",
            isi: pelanggan,
        },
        Kelompok {
            judul: "Jenis barang",
            isi: jenis,
        },
        Kelompok {
            judul: "Kendaraan",
            isi: kendaraan,
        },
    ])
}

/// Probe loopback milik proses: hanya metadata READ ONLY, tanpa nama atau akun.
pub async fn kesiapan(request: Request) -> Response {
    if !crate::riwayat::instance_cocok(&request) {
        return StatusCode::FORBIDDEN.into_response();
    }
    let hasil = async {
        let mut tx = crate::riwayat::transaksi().await?;
        let read_only: String = sqlx::query_scalar("SHOW transaction_read_only")
            .fetch_one(&mut *tx)
            .await?;
        tx.commit().await?;
        Ok::<_, sqlx::Error>(read_only)
    };
    match tokio::time::timeout(std::time::Duration::from_secs(3),hasil).await {
        Ok(Ok(mode)) if mode=="on" => (StatusCode::OK,Json(serde_json::json!({"reader":"laravel-rust-acuan","read_only":true,"pool_max":2,"contract":1}))).into_response(),
        _ => StatusCode::SERVICE_UNAVAILABLE.into_response(),
    }
}
