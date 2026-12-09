use crate::business::{models::detail::*, ports::detail::Repository};
pub struct Detail<R>(pub R);
impl<R: Repository> Detail<R> {
    pub async fn jalan(&self, sah: bool, p: Pilihan) -> Result<Rincian, Gagal> {
        if !sah {
            return Err(Gagal::Akses);
        }
        if p.id <= 0 {
            return Err(Gagal::Pilihan);
        }
        self.0.baca(p.id).await
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Never;
    impl Repository for Never {
        async fn baca(&self, _: i32) -> Result<Rincian, Gagal> {
            panic!("repository must not be reached")
        }
    }
    #[tokio::test]
    async fn akses_dan_id_sebelum_pembacaan() {
        assert!(matches!(
            Detail(Never).jalan(false, Pilihan { id: 1 }).await,
            Err(Gagal::Akses)
        ));
        for id in [0, -1] {
            assert!(matches!(
                Detail(Never).jalan(true, Pilihan { id }).await,
                Err(Gagal::Pilihan)
            ));
        }
    }
}
