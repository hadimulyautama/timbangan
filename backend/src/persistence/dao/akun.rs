use crate::business::models::akun::Profil;
use laravel::db;
pub async fn baca(id:i32)->laravel::Result<Option<Profil>>{
 db::transaction(async|tx|{
  tx.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY").statement().await?;
  crate::riwayat::pastikan_ruang().await?;
  let row=tx.query("SELECT nama,username,(akun_id IS NOT NULL) AS tertaut,perangkat_kode,CASE WHEN terakhir_login IS NULL THEN NULL ELSE to_char(terakhir_login AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US\"+00:00\"') END AS terakhir_login FROM timbangan_akun WHERE id=$1 AND status='aktif'").bind(id).select_one().await?;
  row.map(|r|Ok(Profil{nama:r.try_get("nama")?,username:r.try_get("username")?,tertaut:r.try_get("tertaut")?,perangkat_kode:r.try_get("perangkat_kode")?,terakhir_login:r.try_get("terakhir_login")?})).transpose()
 }).await
}
