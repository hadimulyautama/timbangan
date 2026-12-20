use laravel::config::database::{ConnectionConfig, Database};
use laravel::db::sqlx::postgres::PgConnectOptions;
use std::str::FromStr;
#[path = "../../../rust-reader/src/acuan.rs"]
pub(crate) mod acuan;
#[path = "../../../rust-reader/src/master.rs"]
pub(crate) mod master;
#[path = "../../../rust-reader/src/master_penimbangan.rs"]
pub(crate) mod master_penimbangan;
#[path = "../../../rust-reader/src/riwayat.rs"]
pub(crate) mod riwayat;
use laravel::foundation::ApplicationBuilder;
use laravel::prelude::*;
pub fn configure() -> ApplicationBuilder {
    riwayat::siapkan().expect("Konfigurasi pembaca riwayat Rust tidak sah");
    Application::configure()
        .with_config(|config, _| {
            let options = PgConnectOptions::from_str(&riwayat::url())
                .expect("URL PostgreSQL")
                .application_name("teraflow-riwayat-laravel-rust");
            let database = config.section_mut::<Database>();
            database.default = "postgres".into();
            database.add_connection(
                "postgres",
                ConnectionConfig::postgres(options)
                    .max_connections(2)
                    .acquire_timeout(std::time::Duration::from_millis(750))
                    .initialize("SET default_transaction_read_only=on")
                    .initialize("SET statement_timeout='2000ms'"),
            );
        })
        .with_routing(|router, _| {
            router.api(|route| {
                route.get("/v1/antrean/partai", antrean);
                route.get("/v1/antrean/truk", antrean_truk);
                route.get("/v1/detail", detail);
                route.get("/v2/detail", detail_v2);
                route.get("/v3/detail", detail_v3);
                route.get("/v1/detail-pengiriman", detail_pengiriman);
                route.get("/v1/detail-transfer", detail_transfer);
                route.get("/v1/detail-tertaut", detail_linked);
                route.get("/v1/timbang-kedua", timbang_kedua);
                route.post("/v1/timbang-kedua/simpan", crate::presentation::controllers::simpan_kedua::save);
                route.post("/v1/jasa-timbang/simpan-sekali", crate::presentation::controllers::simpan_sekali::save);
                route.post("/v1/partai/tambah-sementara", crate::presentation::controllers::partai_append::save);
                route.post("/v1/partai/selesai", crate::presentation::controllers::partai_finish::save);
                route.post("/v1/partai/tambah-selesai", crate::presentation::controllers::partai_add_finish::save);
                route.post("/v1/partai/buat-sementara", crate::presentation::controllers::partai_create::save);
                route.post("/v1/barang-masuk/simpan-pertama", crate::presentation::controllers::first_incoming::save);
                route.post("/v1/transfer/simpan-pertama", crate::presentation::controllers::first_transfer::save);
                route.post("/v1/retur-masuk/simpan-pertama", crate::presentation::controllers::first_return::save);
                route.post("/v1/retur-keluar/simpan-pertama", crate::presentation::controllers::first_return_outgoing::save);
                route.post("/v1/jasa/simpan-pertama", crate::presentation::controllers::first_jasa::save);
                route.post("/v1/jasa-timbang/simpan-pertama-dua", crate::presentation::controllers::first_bebas_two::save);
                route.get("/v1/rekap", rekap);
                route.get("/v1/pengaturan/akun", akun_saya);
                route.get("/v1/pengiriman-form", pengiriman_form);
                route.get("/v1/jasa-form", jasa_form);
                route.get("/v1/retur-form", retur_form);
                route.get("/v1/jasa-timbang-form", jasa_timbang);
                route.get("/v1/partai-form", partai_form);
                route.get("/v1/transfer-ui-form", transfer_form);
                route.get("/v1/retur-keluar-form", retur_keluar_form);
                route.get("/riwayat", riwayat::index);
                route.get("/v1/acuan", acuan::index);
                route.get("/v1/acuan/readiness", acuan::kesiapan);
                route.get("/v1/master-penimbangan", master_penimbangan::index);
                route.get(
                    "/v1/master-penimbangan/readiness",
                    master_penimbangan::kesiapan,
                );
                route.get("/readiness", riwayat::readiness);
            });
            router.health("/up");
        })
}

// Single composition root: the endpoint/controller only receive a use case.
async fn antrean(request: Request) -> Response {
    let use_case = crate::business::use_cases::antrean::Daftar(
        crate::persistence::repositories::antrean::Postgres,
    );
    crate::presentation::endpoints::antrean::daftar(request, &use_case).await
}

async fn antrean_truk(request:Request)->Response {
    let uc=crate::business::use_cases::antrean::DaftarTruk(crate::persistence::repositories::antrean::PostgresTruk);
    crate::presentation::endpoints::antrean::daftar_truk(request,&uc).await
}

async fn detail(request: Request) -> Response {
    let use_case = crate::business::use_cases::detail::Detail(
        crate::persistence::repositories::detail::Postgres,
    );
    crate::presentation::endpoints::detail::baca(request, &use_case).await
}

async fn detail_v2(request: Request) -> Response {
    let use_case = crate::business::use_cases::detail::Detail(
        crate::persistence::repositories::detail::PostgresV2,
    );
    crate::presentation::endpoints::detail::baca_v2(request, &use_case).await
}

async fn detail_v3(request: Request) -> Response {
    let use_case = crate::business::use_cases::detail::Detail(
        crate::persistence::repositories::detail::PostgresV3,
    );
    crate::presentation::endpoints::detail::baca_v3(request, &use_case).await
}

async fn detail_pengiriman(request:Request)->Response{
    let use_case=crate::business::use_cases::detail::Detail(crate::persistence::repositories::detail::PostgresPengiriman);
    crate::presentation::endpoints::detail::baca_pengiriman(request,&use_case).await
}

async fn rekap(request:Request)->Response {
    let uc=crate::business::use_cases::rekap::Rekap(crate::persistence::repositories::rekap::Postgres);
    crate::presentation::endpoints::rekap::baca(request,&uc).await
}

async fn akun_saya(request:Request)->Response{
 let uc=crate::business::use_cases::akun::Baca(crate::persistence::repositories::akun::Postgres);
 crate::presentation::endpoints::akun::baca(request,&uc).await
}

async fn pengiriman_form(request:Request)->Response{
 let uc=crate::business::use_cases::pengiriman_form::Baca(crate::persistence::repositories::pengiriman_form::Postgres);
 crate::presentation::endpoints::pengiriman_form::baca(request,&uc).await
}

async fn jasa_form(request:Request)->Response{
 let uc=crate::business::use_cases::jasa_form::Baca(crate::persistence::repositories::jasa_form::Postgres);
 crate::presentation::endpoints::jasa_form::baca(request,&uc).await
}

async fn retur_form(request:Request)->Response{
 let uc=crate::business::use_cases::retur_form::Baca(crate::persistence::repositories::retur_form::Postgres);
 crate::presentation::endpoints::retur_form::baca(request,&uc).await
}

async fn retur_keluar_form(request:Request)->Response{
 let uc=crate::business::use_cases::retur_form::Baca(crate::persistence::repositories::retur_form::Postgres);
 crate::presentation::endpoints::retur_form::baca_keluar(request,&uc).await
}

async fn jasa_timbang(request:Request)->Response{
 let uc=crate::business::use_cases::jasa_timbang::Baca(crate::persistence::repositories::jasa_timbang::Postgres);
 crate::presentation::endpoints::jasa_timbang::baca(request,&uc).await
}

async fn partai_form(request:Request)->Response{
 let uc=crate::business::use_cases::partai_form::Baca(crate::persistence::repositories::partai_form::Postgres);
 crate::presentation::endpoints::partai_form::baca(request,&uc).await
}

async fn transfer_form(request:Request)->Response{
 let uc=crate::business::use_cases::transfer_form::Baca(crate::persistence::repositories::transfer_form::Postgres);
 crate::presentation::endpoints::transfer_form::baca(request,&uc).await
}

async fn detail_transfer(request:Request)->Response{
 let uc=crate::business::use_cases::detail::DetailTransfer(crate::persistence::repositories::detail::PostgresTransfer);
 crate::presentation::endpoints::detail::baca_transfer(request,&uc).await
}

async fn timbang_kedua(request:Request)->Response{let uc=crate::business::use_cases::timbang_kedua::Form(crate::persistence::repositories::timbang_kedua::Postgres);crate::presentation::endpoints::timbang_kedua::read(request,&uc).await}

async fn detail_linked(request:Request)->Response{
 let uc=crate::business::use_cases::detail::DetailTertaut(crate::persistence::repositories::detail::PostgresLinked);
 crate::presentation::endpoints::detail::baca_linked(request,&uc).await
}
