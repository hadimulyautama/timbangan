//! Peran yang berlaku sekarang, dari aturan perusahaan dan bukan dari profil
//! lokal: peran di Console boleh berbeda dari salinannya di TeraFlow.
use laravel::db::AnyTransaction;

pub async fn masih_sah(
    tx: &mut AnyTransaction<'_>, id: i32, peran: &str, versi: i32, perusahaan: i64,
) -> laravel::Result<bool> {
    let baris = tx.query(include_str!("detail_linked_access.sql"))
        .bind(id).bind(perusahaan as i32).select_one().await?;
    let Some(baris) = baris else { return Ok(false) };
    Ok(baris.try_get::<Option<String>>("effective_role")?.as_deref() == Some(peran)
        && baris.try_get::<i32>("token_version")? == versi)
}
