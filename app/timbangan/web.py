"""Perakitan webapp Timbangan: template, filter, penanganan error, router.

Dipasang lewat `pasang(app)` — modul tetap mandiri, satu baris untuk
menyematkan atau melepas. Itu yang memungkinkan modul ini nanti dijalankan
sebagai service Railway tersendiri tanpa mengubah kode sedikit pun.
"""
from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import quote

from sqlalchemy.exc import DBAPIError
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.timbangan import format as fmt
from app.timbangan import logic
from app.timbangan.pengiriman import kelompok, ringkasan
from app.timbangan.config import tsettings
from app.timbangan.models import (
    JENIS_FOTO,
    ROLE_LABEL,
    ROLES,
    STATUS_SUPPLIER,
    TIKET_DITUTUP_PAKSA,
    TIKET_SELESAI,
    TIKET_TERBUKA,
)

log = logging.getLogger("timbangan.web")

BASE_DIR = Path(__file__).parent
PREFIX = "/timbangan"

# Dinaikkan bila CSS/JS berubah, supaya perangkat tidak memakai berkas lama.
VERSI = "146"

#: Warna tiap status. Dipisahkan dari `logic` karena ini urusan tampilan.
NADA_STATUS = {
    logic.NORMAL: "aman",
    logic.PERLU_PEMERIKSAAN: "hati",
    logic.INVESTIGASI: "bahaya",
    logic.KURANG: "bahaya",
    logic.KELEBIHAN: "hati",
    logic.TANPA_KONTROL: "netral",
}

NAMA_JENIS = {a.kode: a.nama for a in logic.JENIS_AWAL}

#: Arah barang dalam kata yang dipakai petugas, bukan kode.
#:
#: Perlu ditampilkan karena nama komoditas saja tidak cukup membedakan: BERAS
#: (pengiriman) dan BERAS_MASUK (pembelian) sama-sama bernama "Beras", jadi di
#: daftar keduanya tampak identik. Dan kata "masuk" tidak boleh dipakai untuk
#: hal lain di layar yang sama — dulu baris tiket berbunyi "Beras · masuk
#: 09:43" yang bermaksud JAM KEDATANGAN, dan terbaca sebagai arah barang.
#: Sebutan lawan transaksi menurut arah barang — satu sumber di `logic`.
PIHAK_LABEL = logic.PIHAK_LABEL

ARAH_LABEL = {
    logic.MASUK: "barang masuk",
    logic.KELUAR: "pengiriman",
    logic.BEBAS: "jasa timbang",
    logic.TRANSFER: "transfer internal",
    logic.RETUR_MASUK: "retur dari pelanggan",
    logic.RETUR_KELUAR: "retur ke supplier",
}


def ringkas_aturan(aturan: logic.AturanJenis) -> str:
    """Satu kalimat aturan komoditas untuk ditempel di atas layar isian.

    Petugas perlu tahu angka apa yang sedang dipakai menilai timbangannya,
    tanpa harus membuka dokumen.
    """
    bagian = []
    tara = aturan.tara_default()
    if aturan.arah in (logic.RETUR_MASUK, logic.RETUR_KELUAR):
        bagian.append("tanpa potongan tara")
    elif aturan.sumber_tara == logic.TARA_MANUAL:
        bagian.append("tara diisi manual")
    elif tara:
        bagian.append(f"tara {fmt.angka(tara, 3)} kg/karung")

    if aturan.ambang_jenis == logic.AMBANG_PER_TON:
        bagian.append(f"batas {fmt.angka(aturan.ambang_nilai, 2)} kg per ton")
    elif aturan.ambang_jenis == logic.AMBANG_PER_KARUNG:
        bagian.append(f"batas {fmt.angka(aturan.ambang_nilai, 3)} kg per karung")
    elif aturan.ambang_jenis == logic.AMBANG_TETAP:
        bagian.append(f"batas {fmt.angka(aturan.ambang_nilai, 0)} kg")

    if aturan.ambang_arah == logic.ARAH_KURANG_SAJA:
        bagian.append("lebih diperbolehkan")
    elif aturan.ambang_arah == logic.ARAH_TIDAK_BOLEH_KURANG:
        bagian.append("tidak boleh kurang")

    return " · ".join(bagian) if bagian else "tanpa kontrol"


templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
from .label_bobot import kg_hasil_tampilan
templates.env.filters.update({
    "kg_hasil_tampilan": kg_hasil_tampilan,
    "angka": fmt.angka, "angka_rinci": fmt.angka_rinci, "kg": fmt.kg, "kg_tanda": fmt.kg_tanda,
    "persen": fmt.persen, "ton": fmt.ton, "tgl": fmt.tgl,
    "tgl_jam": fmt.tgl_jam, "iso": fmt.iso, "jam": fmt.jam,
    "audit_nilai": fmt.audit_nilai,
})
templates.env.globals.update({
    "PREFIX": PREFIX,
    "kelompok_pengiriman": kelompok,
    "ringkasan_pengiriman": ringkasan,
    "VERSI": VERSI,
    "PERUSAHAAN": tsettings.perusahaan_nama,
    "PRINTER_URL": tsettings.printer_url,
    "PRINTER_DEVID": tsettings.printer_devid,
    "ALAMAT": tsettings.perusahaan_alamat,
    "TELEPON": tsettings.perusahaan_telepon,
    "STATUS_LABEL": logic.STATUS_LABEL,
    "STATUS_WAJIB_PERIKSA": logic.STATUS_WAJIB_PERIKSA,
    "NADA_STATUS": NADA_STATUS,
    "NAMA_JENIS": NAMA_JENIS,
    "ARAH_LABEL": ARAH_LABEL,
    "PIHAK_LABEL": PIHAK_LABEL,
    "ringkas_aturan": ringkas_aturan,
    "timbang_pertama_bermuatan": logic.timbang_pertama_bermuatan,
    "MASUK": logic.MASUK,
    "KELUAR": logic.KELUAR,
    "BEBAS": logic.BEBAS,
    "TRANSFER": logic.TRANSFER,
    "RETUR_MASUK": logic.RETUR_MASUK,
    "RETUR_KELUAR": logic.RETUR_KELUAR,
    "TIKET_TERBUKA": TIKET_TERBUKA,
    "TIKET_SELESAI": TIKET_SELESAI,
    "TIKET_DITUTUP_PAKSA": TIKET_DITUTUP_PAKSA,
    "STATUS_SUPPLIER": STATUS_SUPPLIER,
    "JENIS_FOTO": JENIS_FOTO,
    "ROLES": ROLES,
    "ROLE_LABEL": ROLE_LABEL,
})


from app.timbangan.breadcrumb import tampil as breadcrumb_susun
templates.env.globals["breadcrumb_susun"] = breadcrumb_susun


def render(request: Request, nama: str, **konteks) -> HTMLResponse:
    """Render template dengan konteks standar (akun, pesan kilat, setelan).

    Setelan diambil dari permintaan ini — bukan dari nilai saat proses
    dinyalakan — supaya angka di layar selalu sama dengan angka yang dipakai
    server menolak input.
    """
    aktif = getattr(request.state, "setelan", None) or {}
    dasar = {
        "akun": getattr(request.state, "akun", None),
        "pesan_ok": request.query_params.get("ok"),
        "pesan_err": request.query_params.get("err"),
        # Namanya "layar", bukan "halaman". Dulu "halaman", dan rute yang
        # memakai paginasi mengirim `halaman=<nomor>` — nomor itu menimpa
        # nama layarnya tanpa suara, sehingga menu Catatan tidak pernah
        # menyala. Dua arti untuk satu kata, dan yang belakangan menang.
        "layar": nama.replace(".html", ""),
        "kembali": None,
        "KAPASITAS_KG": aktif.get(
            "kapasitas_jembatan_kg", tsettings.kapasitas_jembatan_kg
        ),
        "KELIPATAN_TERA": aktif.get(
            "kelipatan_tera_kg", tsettings.kelipatan_tera_kg
        ),
        "JUMLAH_TIKET": getattr(request.state, "jumlah_tiket", 0),
    }
    dasar.update(konteks)
    return templates.TemplateResponse(request, nama, dasar)


async def galat_db(db, exc: Exception, apa: str) -> str:
    """Kalimat untuk petugas saat BASIS DATA menolak menyimpan (R-T-01).

    Insiden 15 September 2026: `StringDataRightTruncationError` lolos dari
    penangkap rute yang hanya mengenal LayananError/ValidasiError, dan yang
    tampil adalah halaman hitam "internal server error". Petugas tak tahu
    apakah timbangannya masuk — dan ketidaktahuan itu sendiri sumber
    kesalahan data (dicatat dua kali, atau tak dicatat sama sekali).

    Jadi tiga hal, selalu: transaksinya DIBATALKAN supaya tak tersimpan
    separuh; yang lengkap masuk log; dan kalimatnya menyebut nasib
    timbangannya. Kode galat ikut supaya admin bisa mencarinya di log
    tanpa petugas harus mengeja pesan Postgres.
    """
    try:
        await db.rollback()
    except Exception:  # noqa: BLE001 — sesi yang sudah rusak tak boleh menutupi galat aslinya
        pass
    asli = getattr(exc, "orig", None)
    kode = type(asli).__name__ if asli is not None else type(exc).__name__
    log.exception("Basis data menolak %s (%s)", apa, kode)
    return (f"Basis data menolak {apa}, jadi timbangan ini TIDAK tersimpan. "
            f"Ulangi sekali lagi; bila terulang, sebutkan kode galat {kode} ke admin.")


def redirect(path: str, *, ok: str | None = None, err: str | None = None):
    """Redirect POST-ke-GET (pola PRG) sambil membawa pesan kilat.

    Tanpa ini, menyegarkan halaman setelah menyimpan akan mengirim ulang
    formulir — di pos timbang itu berarti transaksi ganda.
    """
    url = f"{PREFIX}{path}"
    if ok:
        url += ("&" if "?" in url else "?") + "ok=" + quote(ok)
    if err:
        url += ("&" if "?" in url else "?") + "err=" + quote(err)
    return RedirectResponse(url, status_code=303)


class StatisTerCache(StaticFiles):
    """Aset beralamat versi boleh dipakai lagi tanpa menunggu jaringan."""

    async def get_response(self, path, scope):
        respons = await super().get_response(path, scope)
        if respons.status_code in (200, 304):
            versi = Request(scope).query_params.get("v")
            respons.headers["Cache-Control"] = (
                "public, max-age=31536000, immutable" if versi == VERSI
                else "public, max-age=3600"
            )
        return respons


def pasang(app: FastAPI) -> None:
    """Sematkan modul Timbangan ke aplikasi FastAPI."""
    from app.timbangan.routes import router
    from app.timbangan.security import AksesDitolak, ButuhLogin

    from app.timbangan.antrean.presentation.endpoints import router as antrean_api
    from app.timbangan.antrean.presentation.controllers import DIST
    from app.timbangan.pengaturan.presentation.endpoints import router as pengaturan_api
    app.include_router(pengaturan_api)
    from app.timbangan.audit_ui.presentation import router as audit_api
    app.include_router(audit_api)
    from app.timbangan.operator.presentation.endpoints import router as operator_api
    app.include_router(operator_api)
    from app.timbangan.beranda.presentation.endpoints import router as beranda_api
    app.include_router(beranda_api)
    from app.timbangan.barang_masuk.presentation.endpoints import router as barang_masuk_api
    app.include_router(barang_masuk_api)
    from app.timbangan.pengiriman_ui.presentation.endpoints import router as pengiriman_ui_api
    app.include_router(pengiriman_ui_api)
    from app.timbangan.jasa_masuk.presentation.endpoints import router as jasa_masuk_api
    app.include_router(jasa_masuk_api)
    from app.timbangan.retur_masuk.presentation.endpoints import router as retur_masuk_api,router_keluar as retur_keluar_api
    app.include_router(retur_masuk_api)
    app.include_router(retur_keluar_api)
    from app.timbangan.jasa_timbang.presentation.endpoints import router as jasa_timbang_api
    app.include_router(jasa_timbang_api)
    from app.timbangan.partai_form.presentation.endpoints import router as partai_form_api
    app.include_router(partai_form_api)
    from app.timbangan.transfer_ui.presentation.endpoints import router as transfer_ui_api
    app.include_router(transfer_ui_api)
    from app.timbangan.timbang_kedua.presentation.endpoints import router as second_weigh_api
    app.include_router(second_weigh_api)
    app.include_router(antrean_api)
    from app.timbangan.detail.presentation.endpoints import router as detail_api,router_v2 as detail_api_v2,router_v3 as detail_api_v3
    app.include_router(detail_api)
    app.include_router(detail_api_v2)
    app.include_router(detail_api_v3)
    from app.timbangan.detail.presentation.endpoints import router_pengiriman as detail_pengiriman_api
    app.include_router(detail_pengiriman_api)
    from app.timbangan.detail.presentation.endpoints import router_transfer
    app.include_router(router_transfer)
    from app.timbangan.detail.presentation.endpoints import router_shipping_cycle
    app.include_router(router_shipping_cycle)
    from app.timbangan.detail.presentation.endpoints import linked_pk_router
    app.include_router(linked_pk_router)
    from app.timbangan.rekap.presentation.endpoints import router as rekap_api
    app.include_router(rekap_api)
    if DIST.is_dir():
        app.mount(f"{PREFIX}/antrean-assets", StaticFiles(directory=str(DIST)),name="antrean_assets")
    app.include_router(router)
    app.mount(
        f"{PREFIX}/static",
        StatisTerCache(directory=str(BASE_DIR / "static")),
        name="timbangan_static",
    )

    @app.exception_handler(ButuhLogin)
    async def _butuh_login(request: Request, exc: ButuhLogin):
        if (request.headers.get("x-teraflow-scope") and request.url.path.startswith(f"{PREFIX}/tiket/") and request.url.path.endswith("/pratinjau")) or request.url.path.startswith((f"{PREFIX}/api/v1/antrean/",f"{PREFIX}/api/v1/barang-masuk/",f"{PREFIX}/api/v1/pengiriman-ui/",f"{PREFIX}/api/v1/jasa-masuk/",f"{PREFIX}/api/v1/retur-masuk/",f"{PREFIX}/api/v1/retur-keluar/",f"{PREFIX}/api/v1/jasa-timbang/",f"{PREFIX}/api/v1/partai-form/",f"{PREFIX}/api/v1/transfer-ui/",f"{PREFIX}/api/v1/timbang-kedua/")) or request.url.path in (f"{PREFIX}/api/v1/detail",f"{PREFIX}/api/v2/detail",f"{PREFIX}/api/v3/detail",f"{PREFIX}/api/v1/detail-pengiriman",f"{PREFIX}/api/v1/detail-transfer",f"{PREFIX}/api/v1/rekap",f"{PREFIX}/api/v1/rekap/konteks",f"{PREFIX}/api/v1/rekap/selisih",f"{PREFIX}/api/v1/pengaturan/katalog",f"{PREFIX}/api/v1/pengaturan/akun",f"{PREFIX}/api/v1/pengaturan/sistem",f"{PREFIX}/api/v1/pengaturan/operasional",f"{PREFIX}/api/v1/audit",f"{PREFIX}/api/v1/riwayat",f"{PREFIX}/api/v1/beranda"):
            return JSONResponse({"code":"SESSION_EXPIRED","message":"Sesi berakhir. Masuk kembali."},status_code=401,headers={"Cache-Control":"no-store"})
        if request.headers.get("x-timbangan-kiriman") or request.url.path.endswith("/kiriman/sesi"):
            return JSONResponse({"tersimpan": False, "pesan": "Sesi habis. Isian tetap di perangkat; masuk kembali dengan akun pembuatnya."}, status_code=401)
        tujuan = request.url.path
        if request.url.query:
            tujuan += "?" + request.url.query
        return RedirectResponse(f"{PREFIX}/masuk?next={quote(tujuan)}", status_code=303)

    @app.exception_handler(AksesDitolak)
    async def _akses_ditolak(request: Request, exc: AksesDitolak):
        if (request.headers.get("x-teraflow-scope") and request.url.path.startswith(f"{PREFIX}/tiket/") and request.url.path.endswith("/pratinjau")) or request.url.path.startswith((f"{PREFIX}/api/v1/antrean/",f"{PREFIX}/api/v1/barang-masuk/",f"{PREFIX}/api/v1/pengiriman-ui/",f"{PREFIX}/api/v1/jasa-masuk/",f"{PREFIX}/api/v1/retur-masuk/",f"{PREFIX}/api/v1/retur-keluar/",f"{PREFIX}/api/v1/jasa-timbang/",f"{PREFIX}/api/v1/partai-form/",f"{PREFIX}/api/v1/transfer-ui/",f"{PREFIX}/api/v1/timbang-kedua/")) or request.url.path in (f"{PREFIX}/api/v1/detail",f"{PREFIX}/api/v2/detail",f"{PREFIX}/api/v3/detail",f"{PREFIX}/api/v1/detail-pengiriman",f"{PREFIX}/api/v1/detail-transfer",f"{PREFIX}/api/v1/rekap",f"{PREFIX}/api/v1/rekap/konteks",f"{PREFIX}/api/v1/rekap/selisih",f"{PREFIX}/api/v1/pengaturan/katalog",f"{PREFIX}/api/v1/pengaturan/akun",f"{PREFIX}/api/v1/pengaturan/sistem",f"{PREFIX}/api/v1/pengaturan/operasional",f"{PREFIX}/api/v1/audit",f"{PREFIX}/api/v1/riwayat",f"{PREFIX}/api/v1/beranda"):
            return JSONResponse({"code":"ACCESS_DENIED","message":str(exc)},status_code=403,headers={"Cache-Control":"no-store"})
        if request.headers.get("x-timbangan-kiriman"):
            return JSONResponse({"tersimpan": False, "pesan": str(exc)}, status_code=403)
        return templates.TemplateResponse(
            request, "error.html",
            {"akun": getattr(request.state, "akun", None),
             "kembali": PREFIX + "/", "kode": 403, "judul": "Akses ditolak",
             "pesan": str(exc)},
            status_code=403,
        )

    @app.exception_handler(logic.ValidasiError)
    async def _angka_tidak_sah(request: Request, exc: logic.ValidasiError):
        # Beberapa formulir kompatibilitas membaca angka sebelum blok simpan.
        # Kosong tetap memakai bawaan; teks angka tidak sah harus terlihat.
        # Pembungkus kiriman PWA mengembalikan 422 dan menyimpan seluruh isian.
        if request.method == 'POST':
            return redirect(request.url.path.removeprefix(PREFIX), err=str(exc))
        return JSONResponse({'error': str(exc)}, status_code=422)

    # Jaring terakhir untuk galat basis data yang lolos dari rute mana pun
    # (R-T-01). Rute simpan sudah menangkapnya sendiri dan kembali ke
    # borangnya; yang sampai ke sini tetap tak boleh jadi halaman hitam tanpa
    # penjelasan. Pesan Postgres-nya TIDAK ikut ke layar — ke log saja.
    @app.exception_handler(DBAPIError)
    async def _galat_basis_data(request: Request, exc: DBAPIError):
        if (request.headers.get("x-teraflow-scope") and request.url.path.startswith(f"{PREFIX}/tiket/") and request.url.path.endswith("/pratinjau")) or request.url.path.startswith((f"{PREFIX}/api/v1/antrean/",f"{PREFIX}/api/v1/barang-masuk/",f"{PREFIX}/api/v1/pengiriman-ui/",f"{PREFIX}/api/v1/jasa-masuk/",f"{PREFIX}/api/v1/retur-masuk/",f"{PREFIX}/api/v1/retur-keluar/",f"{PREFIX}/api/v1/jasa-timbang/",f"{PREFIX}/api/v1/partai-form/",f"{PREFIX}/api/v1/transfer-ui/",f"{PREFIX}/api/v1/timbang-kedua/")) or request.url.path in (f"{PREFIX}/api/v1/detail",f"{PREFIX}/api/v2/detail",f"{PREFIX}/api/v3/detail",f"{PREFIX}/api/v1/detail-pengiriman",f"{PREFIX}/api/v1/detail-transfer",f"{PREFIX}/api/v1/rekap",f"{PREFIX}/api/v1/rekap/konteks",f"{PREFIX}/api/v1/rekap/selisih",f"{PREFIX}/api/v1/pengaturan/katalog",f"{PREFIX}/api/v1/pengaturan/akun",f"{PREFIX}/api/v1/pengaturan/sistem",f"{PREFIX}/api/v1/pengaturan/operasional",f"{PREFIX}/api/v1/audit",f"{PREFIX}/api/v1/riwayat",f"{PREFIX}/api/v1/beranda"):
            log.exception("Antrean authentication/read database unavailable")
            return JSONResponse({"code":"READ_UNAVAILABLE","message":"Daftar belum dapat dibaca. Coba lagi."},status_code=503,headers={"Cache-Control":"no-store"})
        asli = getattr(exc, "orig", None)
        kode = type(asli).__name__ if asli is not None else type(exc).__name__
        log.exception("Galat basis data tak tertangkap pada %s %s (%s)",
                      request.method, request.url.path, kode)
        return templates.TemplateResponse(
            request, "error.html",
            {"akun": getattr(request.state, "akun", None),
             "kembali": PREFIX + "/", "kode": 500, "judul": "Basis data menolak",
             "pesan": ("Basis data menolak permintaan ini, jadi yang Anda kirim TIDAK "
                       f"tersimpan. Ulangi sekali lagi; bila terulang, sebutkan kode "
                       f"galat {kode} ke admin.")},
            status_code=500,
        )

    log.info("Modul Timbangan terpasang di %s", PREFIX)
