use crate::business::{models::antrean::*, services::antrean::*};
use laravel::db;
// Only TeraFlow-owned ticket/step data and read-only canonical partner names.
// Shipping search/snapshots/transfer remain the canonical Native reader.
pub async fn baca(f: Filter) -> laravel::Result<Option<Halaman>> {
    db::transaction(async |tx| {
        tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
        crate::riwayat::pastikan_ruang().await?;
        let counts=tx.query(r#"SELECT
          count(*) FILTER (WHERE cara_timbang='PARTAI') AS partai,
          count(*) FILTER (WHERE cara_timbang<>'PARTAI') AS truk,
          count(*) FILTER (WHERE cara_timbang='PARTAI' AND
             (arah='KELUAR' OR pengiriman_snapshot IS NOT NULL OR lintasan_transfer IS NOT NULL)) AS integrasi
          FROM timbangan_transaksi WHERE status_transaksi='AKTIF' AND status_tiket='TERBUKA'"#)
          .select_one().await?.ok_or_else(||laravel::Error::msg("Hitungan kosong"))?;
        if counts.try_get::<i64>("integrasi")? > 0 {return Ok(None);}
        let total:i64=counts.try_get("partai")?;
        let halaman=nomor_halaman(total,&f);
        let rows=tx.query(r#"SELECT t.id,t.kode,t.jenis_kode,t.arah,t.jasa,t.timbang1_kg::text AS berat_kg,
          COALESCE(NULLIF(COALESCE(s.nama_supplier,p.nama_pelanggan),''),NULLIF(t.pihak_nama,''),'—') AS pihak,
          COALESCE(t.timbang1_waktu,t.timbang1_waktu_sistem,t.created_at)::text AS waktu,
          (SELECT count(*) FROM timbangan_penimbangan n WHERE n.transaksi_id=t.id) AS langkah
          FROM timbangan_transaksi t LEFT JOIN suppliers s ON s.id=t.supplier_id
          LEFT JOIN pelanggan p ON p.id=t.pelanggan_id
          WHERE t.status_transaksi='AKTIF' AND t.status_tiket='TERBUKA' AND t.cara_timbang='PARTAI'
          ORDER BY COALESCE(t.timbang1_waktu,t.timbang1_waktu_sistem,t.created_at),t.id LIMIT $1 OFFSET $2"#)
          .bind(f.ukuran).bind((halaman-1)*f.ukuran).select().await?;
        let baris=rows.into_iter().map(|r|Ok(Tiket{
            id:r.try_get("id")?,kode:r.try_get("kode")?,pihak:r.try_get("pihak")?,
            jenis_kode:r.try_get("jenis_kode")?,arah:r.try_get("arah")?,jasa:r.try_get("jasa")?,
            berat_kg:r.try_get("berat_kg")?,waktu:r.try_get("waktu")?,langkah:r.try_get("langkah")?,
        })).collect::<laravel::Result<Vec<_>>>()?;
        Ok(Some(Halaman{total,truk:counts.try_get("truk")?,partai:total,halaman,ukuran:f.ukuran,baris}))
    }).await
}

/// Only the no-search/no-activity path is sent here by the Native adapter.
/// Reject the whole tab before pagination when any integrated Truck is present.
pub async fn baca_truk(f: Filter) -> laravel::Result<Option<HalamanTruk>> {
    db::transaction(async |tx| {
        tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
        crate::riwayat::pastikan_ruang().await?;
        let counts = tx.query(r#"SELECT
            count(*) FILTER (WHERE cara_timbang='PARTAI') AS partai,
            count(*) FILTER (WHERE cara_timbang<>'PARTAI') AS truk,
            count(*) FILTER (WHERE cara_timbang<>'PARTAI' AND
                (arah IN ('KELUAR','TRANSFER') OR pengiriman_snapshot IS NOT NULL OR lintasan_transfer IS NOT NULL)) AS integrasi
            FROM timbangan_transaksi WHERE status_transaksi='AKTIF' AND status_tiket='TERBUKA'"#)
            .select_one().await?.ok_or_else(||laravel::Error::msg("Hitungan kosong"))?;
        if counts.try_get::<i64>("integrasi")? > 0 { return Ok(None); }
        let total:i64 = counts.try_get("truk")?;
        let halaman = nomor_halaman(total,&f);
        let rows = tx.query(r#"SELECT t.id,t.kode,t.jenis_kode,t.arah,t.jasa,t.nomor_polisi,
            COALESCE(NULLIF(COALESCE(s.nama_supplier,p.nama_pelanggan),''),NULLIF(t.pihak_nama,''),'—') AS pihak,
            COALESCE(t.timbang1_waktu,t.timbang1_waktu_sistem,t.created_at)::text AS waktu,
            t.timbang1_waktu_sistem::text AS waktu_sistem
            FROM timbangan_transaksi t LEFT JOIN suppliers s ON s.id=t.supplier_id
            LEFT JOIN pelanggan p ON p.id=t.pelanggan_id
            WHERE t.status_transaksi='AKTIF' AND t.status_tiket='TERBUKA' AND t.cara_timbang<>'PARTAI'
            ORDER BY COALESCE(t.timbang1_waktu,t.timbang1_waktu_sistem,t.created_at),t.id LIMIT $1 OFFSET $2"#)
            .bind(f.ukuran).bind((halaman-1)*f.ukuran).select().await?;
        let baris = rows.into_iter().map(|r|Ok(TiketTruk {
            id:r.try_get("id")?,kode:r.try_get("kode")?,pihak:r.try_get("pihak")?,
            jenis_kode:r.try_get("jenis_kode")?,arah:r.try_get("arah")?,jasa:r.try_get("jasa")?,
            nomor_polisi:r.try_get("nomor_polisi")?,waktu:r.try_get("waktu")?,
            waktu_sistem:r.try_get("waktu_sistem")?,
        })).collect::<laravel::Result<Vec<_>>>()?;
        Ok(Some(HalamanTruk{total,truk:total,partai:counts.try_get("partai")?,halaman,ukuran:f.ukuran,baris}))
    }).await
}
