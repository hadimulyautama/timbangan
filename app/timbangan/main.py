"""Titik masuk aplikasi Pos Timbang.

Sengaja TIDAK memuat bot Telegram, poller, maupun modul produksi — deploy pos
timbang tidak boleh sanggup menjatuhkan bot yang sedang melayani manajemen,
dan sebaliknya. Sejak 31 Agustus 2026 pemisahan itu bukan lagi soal service
saja melainkan repo: keduanya tidak lagi saling memicu rilis.

Migrasi TIDAK dijalankan dari sini melainkan oleh entrypoint image
(`deploy/entrypoint.sh` → `scripts/siapkan_skema.py`), sebelum server menyala.
Dulu migrasi memang dilewati sama sekali karena riwayatnya milik service lain;
sekarang repo ini memiliki rangkaiannya sendiri dengan tabel versi terpisah.

Yang tetap dikerjakan di sini adalah menyemai master komoditas dan akun Admin
pertama — aman dijalankan berulang: hanya menambah yang belum ada, tidak
pernah menimpa aturan yang sudah disetel dari layar.

Jalankan:  uvicorn app.timbangan.main:app --host 0.0.0.0 --port $PORT
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.responses import RedirectResponse

from app.timbangan.web import PREFIX, pasang

logging.basicConfig(
    level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s"
)
log = logging.getLogger("timbangan")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.timbangan import service
    from app.timbangan.monitoring import pengumpul
    pengumpul.mulai()
    from app.timbangan.db import sesi_db

    try:
        async with sesi_db() as db:
            ditambah = await service.pastikan_jenis(db)
            if ditambah:
                log.info("Master komoditas: %d baris ditambahkan", ditambah)
            if await service.pastikan_admin(db):
                log.info("Akun admin awal dibuat")
    except Exception:
        # Penyemaian gagal tidak boleh menahan service menyala — halaman
        # tetap dapat dilayani, dan aturan bawaan dari kode tetap berlaku.
        log.exception("Penyemaian awal gagal (lanjut jalan)")
    import asyncio
    from contextlib import suppress
    from app.timbangan.transfer_pk import pekerja
    tugas=asyncio.create_task(pekerja())
    from app.timbangan.salinan.services import pekerja as tarik_salinan
    tugas_salinan=asyncio.create_task(tarik_salinan())
    from app.timbangan import hitung_rust, riwayat_rust
    latar=[tugas,tugas_salinan]
    try:
        await riwayat_rust.mulai()
        latar.append(asyncio.create_task(hitung_rust.pekerja()))
        yield
    finally:
        await riwayat_rust.tutup()
        await pengumpul.tutup()
        for t in latar:
            t.cancel()
            with suppress(asyncio.CancelledError):await t


app = FastAPI(title="Pos Timbang — PT Hadi Mulya Utama", lifespan=lifespan)
from app.timbangan import monitoring as monitoring_web
from hmu_identitas.monitoring import MonitoringHTTP
app.add_middleware(MonitoringHTTP,pengumpul=monitoring_web.pengumpul,pelaku=monitoring_web.pelaku_state,skrip='/timbangan/monitoring/aktivitas.js?v='+monitoring_web.VERSI)
app.include_router(monitoring_web.router)
from app.timbangan.klaim.presentation.endpoints import router as klaim_router
app.include_router(klaim_router)
from app.timbangan.salinan.endpoints import router as salinan_router
app.include_router(salinan_router)
pasang(app)


@app.get("/")
async def akar():
    return RedirectResponse(f"{PREFIX}/")


@app.get("/health")
async def health(response: Response = None) -> dict:
    """Kesehatan, termasuk apakah SKEMA-nya selaras dengan kode ini.

    X-03 membuat migrasi 0027–0029 terlewat diam-diam, sehingga setiap kueri
    tiket gagal karena kolom yang tak pernah dibuat — sementara jawaban ini
    tetap "ok". Pos timbang menyala, tak bisa dipakai, dan tak ada satu tanda
    pun yang menyebut sebabnya. Temuan QA X-04.
    """
    if response is not None:
        response.headers['Cache-Control']='no-store'
        from app.timbangan.klaim.business.services import ringkasan as ringkas_klaim
        try:response.headers['X-TeraFlow-Klaim']=await ringkas_klaim()
        except Exception:response.headers['X-TeraFlow-Klaim']='tak-terbaca'
        from app.timbangan.salinan.services import ringkasan_kesehatan
        try:response.headers['X-TeraFlow-Salinan']=await ringkasan_kesehatan()
        except Exception:response.headers['X-TeraFlow-Salinan']='tak-terbaca'
        from app.timbangan import hitung_rust
        response.headers['X-TeraFlow-Hitung']=hitung_rust.ringkasan_cocok()
        try:response.headers['X-TeraFlow-Penulis']=await hitung_rust.ringkasan_jalur()
        except Exception:response.headers['X-TeraFlow-Penulis']='tak-terbaca'
        from app.timbangan.audit_ui.presentation import siap as audit_ui_ready
        response.headers["X-TeraFlow-Audit-UI"]="react-ready" if audit_ui_ready() else "native"
        from app.timbangan.pengaturan.presentation.controllers import siap_operasional
        response.headers["X-TeraFlow-Operational-UI"]="react-ready" if siap_operasional() else "native"
        from app.timbangan.barang_masuk.write.native_plain import status as plain_status
        response.headers['X-TeraFlow-Native-Plain-Receipt']=plain_status()
        from app.timbangan.barang_masuk.write.native_plain import external_status
        response.headers['X-TeraFlow-Native-Plain-External-Receipt']=external_status()
        from app.timbangan.barang_masuk.write.first import plain_available as plain_first
        from app.timbangan.timbang_kedua.write.writer import plain_available as plain_draft
        response.headers['X-TeraFlow-Plain-Incoming-Writer']='laravel-rust-ready' if plain_first() and plain_draft() else 'native'
        from app.timbangan.barang_masuk.write.first import plain_external_available as external_first
        from app.timbangan.timbang_kedua.write.writer import plain_external_available as external_draft
        response.headers['X-TeraFlow-Plain-External-Incoming-Writer']='laravel-rust-ready' if external_first() and external_draft() else 'native'
        from app.timbangan.barang_masuk.write.first import queued_external_identity_available
        from app.timbangan.barang_masuk.write.driver_identity import database_ready as queue_driver_ready
        from app.timbangan.barang_masuk.write.new_vehicle import available as queue_vehicle_ready
        response.headers['X-TeraFlow-Queued-External-Identity-Writer']='laravel-rust-ready' if queued_external_identity_available() and queue_vehicle_ready() and await queue_driver_ready() else 'native'
        from app.timbangan.timbang_kedua.write.writer import runtime_available
        from app.timbangan.jasa_timbang.write import plain as bebas_plain
        from app.timbangan.jasa_timbang.write import writer as bebas_once, first_two as bebas_two
        response.headers['X-TeraFlow-Native-Plain-Bebas-Receipt']=bebas_plain.native_status()
        response.headers['X-TeraFlow-Plain-Bebas-Writer']='laravel-rust-ready' if (bebas_once.runtime_available() and bebas_two.runtime_available() and await bebas_once.identity_ready() and all(bebas_plain.available(cap) for cap in ('first_bebas_plain_once_v1','first_bebas_plain_two_v1','second_bebas_plain_v1')) and runtime_available('sementara',bebas=True) and runtime_available('selesai',bebas=True)) else 'native'
        from app.timbangan import mandiri_plain
        from app.timbangan.jasa_masuk.write.first import runtime_available as jasa_plain_first
        from app.timbangan.transfer_ui.write.first import identity_ready as transfer_plain_identity
        response.headers['X-TeraFlow-Native-Plain-Mandiri-Receipt']=mandiri_plain.native_status()
        response.headers['X-TeraFlow-Plain-Mandiri-Writer']='laravel-rust-ready' if (jasa_plain_first() and await transfer_plain_identity() and all(mandiri_plain.available(f,s) for f in ('jasa','transfer') for s in ('first','second')) and all(runtime_available(a,**{f:True}) for f in ('jasa','transfer') for a in ('sementara','selesai'))) else 'native'
        from app.timbangan.retur_masuk.write import plain as return_plain
        from app.timbangan.retur_masuk.write.first import runtime_available as return_plain_in
        from app.timbangan.retur_masuk.write.first_outgoing import runtime_available as return_plain_out
        response.headers['X-TeraFlow-Native-Plain-Return-Receipt']=return_plain.native_status()
        response.headers['X-TeraFlow-Plain-Return-Writer']='laravel-rust-ready' if (return_plain_in() and return_plain_out() and queue_vehicle_ready() and await queue_driver_ready() and all(return_plain.available(f,s) for f in return_plain.FAMILIES for s in ('first','second')) and all(runtime_available(a,**{flag:True}) for flag in ('retur','retur_keluar') for a in ('sementara','selesai'))) else 'native'
        response.headers['X-TeraFlow-Second-Writer']='laravel-rust-ready' if runtime_available() else 'native'
        response.headers['X-TeraFlow-Second-Draft-Writer']='laravel-rust-ready' if runtime_available('sementara') else 'native'
        response.headers['X-TeraFlow-Second-Jasa-Draft-Writer']='laravel-rust-ready' if runtime_available('sementara',jasa=True) else 'native'
        response.headers['X-TeraFlow-Second-Jasa-Writer']='laravel-rust-ready' if runtime_available('selesai',jasa=True) else 'native'
        response.headers['X-TeraFlow-Second-Bebas-Draft-Writer']='laravel-rust-ready' if runtime_available('sementara',bebas=True) else 'native'
        response.headers['X-TeraFlow-Second-Bebas-Writer']='laravel-rust-ready' if runtime_available('selesai',bebas=True) else 'native'
        from app.timbangan.jasa_timbang.write.writer import runtime_available as once_ready,identity_ready as once_identity_ready
        response.headers['X-TeraFlow-Once-Identity-Writer']='laravel-rust-ready' if await once_identity_ready() else 'native'
        from app.timbangan.transfer_ui.write.first import identity_ready as transfer_identity_ready
        response.headers['X-TeraFlow-Transfer-Identity-Writer']='laravel-rust-ready' if await transfer_identity_ready() else 'native'
        from app.timbangan.retur_masuk.write.first import runtime_available as return_first_ready
        from app.timbangan.barang_masuk.write.driver_identity import database_ready as return_driver_ready
        response.headers['X-TeraFlow-Return-Incoming-Writer']='laravel-rust-ready' if return_first_ready() and runtime_available('sementara',retur=True) and runtime_available('selesai',retur=True) and await return_driver_ready() else 'native'
        from app.timbangan.retur_masuk.write.first_outgoing import runtime_available as return_outgoing_first_ready
        response.headers['X-TeraFlow-Return-Outgoing-Writer']='laravel-rust-ready' if return_outgoing_first_ready() and runtime_available('sementara',retur_keluar=True) and runtime_available('selesai',retur_keluar=True) and await return_driver_ready() else 'native'
        response.headers['X-TeraFlow-Bebas-Once-Writer']='laravel-rust-ready' if once_ready() else 'native'
        from app.timbangan.timbang_kedua.presentation.controllers import siap as second_ui_ready
        from app.timbangan.timbang_kedua.business.services import transfer_ui_enabled
        response.headers['X-TeraFlow-Second-Transfer-UI']='react-ready'if second_ui_ready()and transfer_ui_enabled()else'native'
        from app.timbangan.timbang_kedua.business.services import return_ui_enabled
        response.headers['X-TeraFlow-Second-Return-UI']='react-ready' if second_ui_ready() and return_ui_enabled() else 'native'
        from app.timbangan.detail.persistence.linked_shipping import enabled as linked_shipping_enabled
        from app.timbangan.detail.presentation.controllers import siap as detail_ui_ready
        response.headers['X-TeraFlow-Linked-Shipping-Detail']='react-ready' if linked_shipping_enabled() and detail_ui_ready() else 'native'
        from app.timbangan.detail.persistence.linked_pk import enabled as linked_pk_enabled
        response.headers['X-TeraFlow-Linked-PK-Detail']='react-ready' if linked_pk_enabled() and detail_ui_ready() else 'native'
        from app.timbangan.detail.persistence.linked_rust import available as linked_rust_available
        response.headers['X-TeraFlow-Linked-Readers']='laravel-rust-ready' if linked_rust_available('shipping') and linked_rust_available('pk') else 'native'
        response.headers['X-TeraFlow-Supplier-Return-Detail']='react-rust-ready' if linked_rust_available('supplier_return') and detail_ui_ready() else 'native'
        response.headers['X-TeraFlow-Customer-Return-Detail']='react-rust-ready' if linked_rust_available('customer_return') and detail_ui_ready() else 'native'
        from app.timbangan.retur_masuk.curah import aktif as return_bulk_enabled
        response.headers['X-TeraFlow-Native-Return-Bulk']='native-ready' if return_bulk_enabled() else 'legacy'
        from app.timbangan.rincian_supplier import efektif_aktif
        response.headers['X-TeraFlow-Supplier-Effective-Reader']='native-ready' if efektif_aktif() else 'legacy-read'
        from app.timbangan.partai_form.write.writer import runtime_available as partai_ready
        response.headers['X-TeraFlow-Partai-Append-Writer']='laravel-rust-ready' if partai_ready() else 'native'
        from app.timbangan.partai_form.write.finish import runtime_available as partai_finish_ready
        response.headers['X-TeraFlow-Partai-Finish-Writer']='laravel-rust-ready' if partai_finish_ready() else 'native'
        from app.timbangan.partai_form.write.add_finish import runtime_available as partai_add_finish_ready
        response.headers['X-TeraFlow-Partai-Add-Finish-Writer']='laravel-rust-ready' if partai_add_finish_ready() else 'native'
        from app.timbangan.partai_form.write.create import runtime_available as partai_create_ready
        response.headers['X-TeraFlow-Partai-Create-Writer']='laravel-rust-ready' if partai_create_ready() else 'native'
        from app.timbangan.partai_form.write import plain as plain_partai
        response.headers['X-TeraFlow-Native-Plain-Partai-Receipt']=plain_partai.native_status()
        response.headers['X-TeraFlow-Plain-Partai-Writer']='laravel-rust-ready'if plain_partai.ready()else'native'
        from app.timbangan.partai_form.write.create import variants_available
        response.headers['X-TeraFlow-Partai-Variants-Writer']='laravel-rust-ready' if variants_available() else 'native'
        from app.timbangan.partai_form.write.create import multi_available
        response.headers['X-TeraFlow-Partai-Multi-Writer']='laravel-rust-ready' if multi_available() else 'native'
        from app.timbangan.partai_form.write.create import direct_finish_available
        response.headers['X-TeraFlow-Partai-Direct-Finish-Writer']='laravel-rust-ready' if direct_finish_available() else 'native'
        from app.timbangan.partai_form.write.create import external_available
        response.headers['X-TeraFlow-Partai-External-Writer']='laravel-rust-ready' if external_available() else 'native'
        from app.timbangan.partai_form.write.writer import batch_available
        response.headers['X-TeraFlow-Partai-Batch-Writer']='laravel-rust-ready' if batch_available() else 'native'
        from app.timbangan.barang_masuk.write.first import runtime_available as first_incoming_available
        response.headers['X-TeraFlow-First-Incoming-Writer']='laravel-rust-ready' if first_incoming_available() else 'native'
        from app.timbangan.barang_masuk.write.first import external_available as first_external_available
        response.headers['X-TeraFlow-First-External-Writer']='laravel-rust-ready' if first_external_available() else 'native'
        from app.timbangan.jasa_timbang.write.first_two import runtime_available as first_bebas_two_available
        response.headers['X-TeraFlow-Bebas-Two-First-Writer']='laravel-rust-ready' if first_bebas_two_available() else 'native'
        from app.timbangan.jasa_masuk.write.first import runtime_available as first_jasa_available
        response.headers['X-TeraFlow-First-Jasa-Writer']='laravel-rust-ready' if first_jasa_available() else 'native'
        from app.timbangan.barang_masuk.write.driver_identity import database_ready as driver_identity_ready
        response.headers['X-TeraFlow-Driver-Identity-Writer']='laravel-rust-ready' if await driver_identity_ready() else 'native'
        from app.timbangan.barang_masuk.write.new_vehicle import available as new_vehicle_available
        response.headers['X-TeraFlow-New-Vehicle-Writer']='laravel-rust-ready' if new_vehicle_available() else 'native'
        from app.timbangan.transfer_ui.write.first import runtime_available as transfer_first_available
        from app.timbangan.timbang_kedua.write.writer import runtime_available as transfer_second_available
        response.headers['X-TeraFlow-Transfer-First-Writer']='laravel-rust-ready' if transfer_first_available() else 'native'
        response.headers['X-TeraFlow-Transfer-Draft-Writer']='laravel-rust-ready' if transfer_second_available('sementara',transfer=True) else 'native'
        response.headers['X-TeraFlow-Transfer-Second-Writer']='laravel-rust-ready' if transfer_second_available('selesai',transfer=True) else 'native'

    from app.timbangan.skema import keadaan

    from app.timbangan.identitas_build import identitas
    skema = await keadaan()
    return dict(identitas(),status="ok" if skema["selaras"] else "skema-tidak-selaras",
        skema=skema,modul="timbangan")


from app.performa import PerformaMiddleware
app.add_middleware(PerformaMiddleware)
