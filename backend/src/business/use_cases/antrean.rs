use crate::business::{models::antrean::*, ports::antrean::Repository, services::antrean::*};
use crate::business::ports::antrean::RepositoryTruk;
pub struct DaftarTruk<R>(pub R);
impl<R: RepositoryTruk> DaftarTruk<R> {
    pub async fn jalan(&self, lingkup: LingkupBaca, f: Filter) -> Result<HalamanTruk, Gagal> {
        if !lingkup.sah { return Err(Gagal::Akses); }
        validasi(&f)?;
        self.0.halaman_truk(f).await
    }
}
pub struct Daftar<R>(pub R);
impl<R: Repository> Daftar<R> {
    pub async fn jalan(&self, lingkup: LingkupBaca, f: Filter) -> Result<Halaman, Gagal> {
        if !lingkup.sah {
            return Err(Gagal::Akses);
        }
        validasi(&f)?;
        self.0.halaman(f).await
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    struct NeverTruk;
    impl RepositoryTruk for NeverTruk {
        async fn halaman_truk(&self, _: Filter) -> Result<HalamanTruk, Gagal> { panic!("invalid truck request reached DAO") }
    }
    #[tokio::test]
    async fn truk_rejects_identity_and_invalid_page_before_read() {
        assert!(matches!(DaftarTruk(NeverTruk).jalan(LingkupBaca{sah:false},Filter{halaman:1,ukuran:20}).await,Err(Gagal::Akses)));
        for (halaman,ukuran) in [(0,20),(-1,20),(i32::MAX as i64+1,20),(1,25),(1,0)] {
            assert!(matches!(DaftarTruk(NeverTruk).jalan(LingkupBaca{sah:true},Filter{halaman,ukuran}).await,Err(Gagal::Filter)));
        }
    }
    struct UnsupportedTruk;
    impl RepositoryTruk for UnsupportedTruk {
        async fn halaman_truk(&self, _: Filter) -> Result<HalamanTruk, Gagal> { Err(Gagal::TidakDidukung) }
    }
    #[tokio::test]
    async fn unsupported_truck_remains_fallback_not_empty_success() {
        assert!(matches!(DaftarTruk(UnsupportedTruk).jalan(LingkupBaca{sah:true},Filter{halaman:1,ukuran:20}).await,Err(Gagal::TidakDidukung)));
    }
    struct Mock;
    impl Repository for Mock {
        async fn halaman(&self, f: Filter) -> Result<Halaman, Gagal> {
            Ok(Halaman {
                total: 21,
                truk: 2,
                partai: 21,
                halaman: nomor_halaman(21, &f),
                ukuran: f.ukuran,
                baris: vec![],
            })
        }
    }
    #[tokio::test]
    async fn menolak_lingkup_dan_filter_sebelum_repo() {
        assert!(matches!(
            Daftar(Mock)
                .jalan(
                    LingkupBaca { sah: false },
                    Filter {
                        halaman: 1,
                        ukuran: 20
                    }
                )
                .await,
            Err(Gagal::Akses)
        ));
        for (h, u) in [(0, 20), (1, 0), (1, 40), (i64::MAX, 100)] {
            assert!(matches!(
                Daftar(Mock)
                    .jalan(
                        LingkupBaca { sah: true },
                        Filter {
                            halaman: h,
                            ukuran: u
                        }
                    )
                    .await,
                Err(Gagal::Filter)
            ));
        }
    }
    #[tokio::test]
    async fn halaman_kosong_dan_batas() {
        for u in [10, 20, 50, 100] {
            let f = Filter {
                halaman: 100,
                ukuran: u,
            };
            assert_eq!(nomor_halaman(0, &f), 1);
            let h = Daftar(Mock)
                .jalan(LingkupBaca { sah: true }, f.clone())
                .await
                .unwrap();
            assert_eq!(h.halaman, nomor_halaman(21, &f));
            assert_eq!(h.ukuran, u);
        }
    }
}
