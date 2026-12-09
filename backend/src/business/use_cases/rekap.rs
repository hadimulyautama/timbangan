use crate::business::{models::rekap::*, ports::rekap::Repository};
pub struct Rekap<R>(pub R);
impl<R: Repository> Rekap<R> {
    pub async fn jalan(&self, admin: bool, p: Periode) -> Result<Ringkasan,Gagal> {
        if !admin { return Err(Gagal::Akses); }
        let format=time::format_description::parse_borrowed::<2>("[year]-[month]-[day]").map_err(|_|Gagal::Periode)?;
        for d in [&p.dari,&p.sampai] {
            time::Date::parse(d,&format).map_err(|_|Gagal::Periode)?;
            if d=="0001-01-01" || d=="9999-12-31" { return Err(Gagal::Periode); }
        }
        // Canonical control-status set is supplied only by the authenticated,
        // source-pinned gateway; dates may be reversed, as on the legacy route.
        if p.status.is_empty() || p.status.len()>8 || p.status.iter().any(|s|s.len()>64) { return Err(Gagal::Periode); }
        self.0.baca(p).await
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Never;
    impl Repository for Never {
        async fn baca(&self,_:Periode)->Result<Ringkasan,Gagal>{panic!("repository reached")}
    }
    #[tokio::test]
    async fn akses_dan_periode_sebelum_repository(){
        let p=||Periode{dari:"2026-01-01".into(),sampai:"2026-01-31".into(),status:vec!["PERLU_PEMERIKSAAN".into()]};
        assert!(matches!(Rekap(Never).jalan(false,p()).await,Err(Gagal::Akses)));
        for d in ["bad","2026-02-30","0001-01-01","9999-12-31"] {
            let mut f=p();f.dari=d.into();
            assert!(matches!(Rekap(Never).jalan(true,f).await,Err(Gagal::Periode)));
        }
    }
}
