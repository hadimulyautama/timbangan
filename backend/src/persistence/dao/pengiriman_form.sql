SELECT jsonb_build_object(
 'contract',1,
 'jenis',(SELECT jsonb_build_object('id',j.id,'kode',j.kode,'nama',j.nama,'urutan',j.urutan,'arah',j.arah,'acuan',j.acuan,'sumber_tara',j.sumber_tara,'tara_tetap_kg',j.tara_tetap_kg,'tara_bawaan_kg',j.tara_bawaan_kg,'ambang_jenis',j.ambang_jenis,'ambang_nilai',j.ambang_nilai,'ambang_arah',j.ambang_arah,'ambang_investigasi_nilai',j.ambang_investigasi_nilai,'rahasia',j.rahasia,'cetak_bukti',j.cetak_bukti,'masa_berlaku_tara_hari',j.masa_berlaku_tara_hari,'boleh_jasa',j.boleh_jasa,'status',j.status,'catatan',j.catatan,'created_at',j.created_at,'updated_at',j.updated_at) FROM timbangan_jenis j WHERE j.kode='PENGIRIMAN'),
 'kendaraan_sejarah',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id DESC),'[]'::jsonb) FROM (
   SELECT t.id,t.nomor_polisi,t.nama_sopir,t.tanggal::text AS tanggal
   FROM timbangan_transaksi t JOIN (
      SELECT nomor_polisi,max(id) AS id_akhir FROM timbangan_transaksi
      WHERE nomor_polisi IS NOT NULL AND nomor_polisi<>'' AND tanggal >= $1::text::date
        AND status_transaksi='AKTIF'
      GROUP BY nomor_polisi ORDER BY max(id) DESC LIMIT 200
   ) last ON last.id_akhir=t.id
 ) x),
 'kendaraan_master',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.nomor_polisi),'[]'::jsonb) FROM (
   SELECT nomor_polisi FROM timbangan_kendaraan WHERE status='aktif'
 ) x),
 'sopir',(SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.nama),'[]'::jsonb) FROM (
   SELECT id,nama FROM timbangan_sopir
 ) x),
 'aliases',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]'::jsonb) FROM (
   SELECT sopir_id,nama FROM timbangan_sopir_alias
 ) x),
 'nomor_terpakai',(SELECT coalesce(jsonb_agg(kode),'[]'::jsonb) FROM timbangan_transaksi WHERE kode LIKE $2)
)::text AS data
