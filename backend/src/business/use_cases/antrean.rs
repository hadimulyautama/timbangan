use crate::business::{models::antrean::*, ports::antrean::Repository, services::antrean::*};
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
