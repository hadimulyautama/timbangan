-- Complete ordered history and stored rule in one snapshot; no sums or writer.
SELECT (t.cara_timbang='PARTAI' AND t.arah='MASUK'
 AND t.pengiriman_pk_id IS NULL AND t.pengiriman_snapshot IS NULL AND t.lintasan_transfer IS NULL) AS supported,
jsonb_build_object('id',t.id,'kode',t.kode,'jenis_kode',t.jenis_kode,
'status_tiket',t.status_tiket,'aturan_snapshot',t.aturan_snapshot,
'pihak',COALESCE(NULLIF(COALESCE(s.nama_supplier,p.nama_pelanggan),''),NULLIF(t.pihak_nama,''),'Pihak'),
'total',COALESCE(t.timbang1_kg,0)::text,
'jumlah_karung',COALESCE((SELECT m.jumlah_karung::text FROM timbangan_muatan m WHERE m.transaksi_id=t.id ORDER BY m.urutan LIMIT 1),''),
'langkah',COALESCE((SELECT jsonb_agg(jsonb_build_object('urutan',p.urutan,'berat_kg',p.berat_kg::text,'waktu',p.waktu::text) ORDER BY p.urutan) FROM timbangan_penimbangan p WHERE p.transaksi_id=t.id),'[]'::jsonb))::text AS ticket
FROM timbangan_transaksi t LEFT JOIN suppliers s ON s.id=t.supplier_id LEFT JOIN pelanggan p ON p.id=t.pelanggan_id WHERE t.id=$1
