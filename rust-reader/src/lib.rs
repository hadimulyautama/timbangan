mod acuan;
mod master;
mod master_penimbangan;
pub mod riwayat;
use laravel::foundation::ApplicationBuilder;
use laravel::prelude::*;
pub fn configure() -> ApplicationBuilder {
    riwayat::siapkan().expect("Konfigurasi pembaca riwayat Rust tidak sah");
    Application::configure().with_routing(|router, _| {
        router.api(|route| {
            route.get("/riwayat", riwayat::index);
            route.get("/v1/acuan", acuan::index);
            route.get("/v1/acuan/readiness", acuan::kesiapan);
            route.get("/v1/master-penimbangan", master_penimbangan::index);
            route.get("/v1/master-penimbangan/readiness", master_penimbangan::kesiapan);
            route.get("/readiness", riwayat::readiness);
        });
        router.health("/up");
    })
}
