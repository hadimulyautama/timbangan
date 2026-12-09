SELECT count(t.id)::bigint AS jumlah,
 count(t.id) FILTER (WHERE t.status_tiket='TERBUKA')::bigint AS tiket_terbuka,
 count(t.id) FILTER (WHERE t.status_kontrol IN (SELECT jsonb_array_elements_text($3::jsonb)))::bigint AS perlu_periksa,
 coalesce(sum(t.selisih_kg),0)::text AS total_selisih_kg,
 coalesce(sum(CASE WHEN t.arah IN ('MASUK','RETUR_MASUK') THEN t.berat_barang_kg ELSE 0 END),0)::text AS masuk_kg,
 coalesce(sum(CASE WHEN t.arah IN ('KELUAR','RETUR_KELUAR') THEN t.berat_barang_kg ELSE 0 END),0)::text AS keluar_kg,
 (coalesce(sum(CASE WHEN t.arah IN ('MASUK','RETUR_MASUK') THEN t.berat_barang_kg ELSE 0 END),0)
  +coalesce(sum(CASE WHEN t.arah IN ('KELUAR','RETUR_KELUAR') THEN t.berat_barang_kg ELSE 0 END),0))::text AS total_barang_kg,
 (SELECT count(p.id) FROM timbangan_pemeriksaan p WHERE p.status='DIBUKA')::bigint AS pemeriksaan_terbuka,
 (SELECT count(p.id) FROM timbangan_pemeriksaan p JOIN timbangan_transaksi x ON x.id=p.transaksi_id WHERE p.status!='SELESAI')::bigint AS jumlah_pemeriksaan_terbuka
FROM timbangan_transaksi t
WHERE t.status_transaksi='AKTIF' AND t.tanggal >= $1::text::date AND t.tanggal <= $2::text::date
