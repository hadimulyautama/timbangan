use crate::business::models::rekap::*;
use laravel::db;
pub async fn baca(p:Periode)->laravel::Result<Ringkasan>{
    db::transaction(async |tx| {
        tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
        crate::riwayat::pastikan_ruang().await?;
        let row=tx.query(include_str!("rekap.sql")).bind(p.dari).bind(p.sampai).bind(p.status).select_one().await?.ok_or_else(||std::io::Error::other("Ringkasan tidak tersedia"))?;
        Ok(Ringkasan{
            jumlah:row.try_get("jumlah")?,tiket_terbuka:row.try_get("tiket_terbuka")?,perlu_periksa:row.try_get("perlu_periksa")?,
            pemeriksaan_terbuka:row.try_get("pemeriksaan_terbuka")?,jumlah_pemeriksaan_terbuka:row.try_get("jumlah_pemeriksaan_terbuka")?,
            masuk_kg:row.try_get("masuk_kg")?,keluar_kg:row.try_get("keluar_kg")?,total_barang_kg:row.try_get("total_barang_kg")?,total_selisih_kg:row.try_get("total_selisih_kg")?,
        })
    }).await
}
