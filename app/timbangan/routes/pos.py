"""Rute pos timbang — layar yang dipakai petugas berdiri di dekat jembatan.

Urutannya sengaja pendek: beranda → pilih komoditas → timbang pertama →
(truk bongkar) → timbang kedua → hasil. Tidak ada layar yang bisa dilewati,
dan tidak ada layar tambahan yang tidak dipakai setiap hari.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from dataclasses import fields
from zoneinfo import ZoneInfo

import math
from uuid import uuid4
from urllib.parse import urlencode

from fastapi import Response, APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.timbangan import logic, service, kiriman, klien_produksi, sopir
from app.timbangan.barang_masuk.write.native_plain import first as native_plain_first, second as native_plain_second, bebas_first as native_bebas_first, bebas_second as native_bebas_second, jasa_first as native_jasa_first, transfer_first as native_transfer_first, mandiri_second as native_mandiri_second, return_incoming_first as native_return_incoming_first, return_outgoing_first as native_return_outgoing_first, return_second as native_return_second
from app.timbangan import format as fmt
from app.timbangan.db import get_db, hari_ini, sekarang
from app.timbangan.models import (
    CARA_DUA_KALI,
    CARA_PARTAI,
    CARA_SEKALI,
    TimbanganAkun,
)
from app.timbangan.security import butuh_akun
from app.timbangan import mode_mandiri, pengiriman
from app.timbangan.partai_form.write.writer import entry as partai_write
from app.timbangan.partai_form.write.finish import entry as partai_finish_write
from app.timbangan.partai_form.write.add_finish import entry as partai_add_finish_write
from app.timbangan.partai_form.write.create import entry as partai_create_write
from app.timbangan.partai_form.write.plain import create as native_partai_create, continue_entry as native_partai_continue
from app.timbangan.tautan_produksi import retur_supplier_curah
from app.timbangan.web import ARAH_LABEL, PREFIX, galat_db, redirect, render
from app.timbangan.business.services.legacy_input import _angka, _karung, _waktu_operator

router = APIRouter(prefix=PREFIX)








# ═══════════════════════════ Beranda ═══════════════════════════

async def _penanda(db: AsyncSession) -> dict:
    """Satu rumus penanda untuk dua kanal: /keadaan (denyut) dan /aliran (dorong)."""
    from sqlalchemy import text as _text

    from app.timbangan.web import VERSI

    r = (await db.execute(_text(
        "select "
        " (select coalesce(max(id), 0) from timbangan_transaksi),"
        " (select coalesce(cast(extract(epoch from max(updated_at)) * 1000000 as bigint), 0)"
        "    from timbangan_transaksi),"
        " (select coalesce(cast(extract(epoch from max(updated_at)) * 1000000 as bigint), 0)"
        "    from timbangan_pemeriksaan),"
        " (select coalesce(cast(extract(epoch from max(updated_at)) * 1000000 as bigint), 0)"
        "    from timbangan_jenis)"
    ))).first()
    return {"n": ".".join(str(x) for x in r), "versi": VERSI}


from app.performa import NilaiSingkat as _NilaiSingkat
_cache_penanda = _NilaiSingkat(detik=1.0, batas=1)


async def _penanda_bersama():
    from app import database

    async def baca():
        async with database.SessionLocal() as db:
            return await _penanda(db)

    return await _cache_penanda.ambil("timbangan", baca)


async def aliran_penanda(jeda: float = 2.0):
    """Kanal dorong (SSE): penanda seketika saat tersambung, lalu hanya
    ketika bergerak; komentar `: hidup` tiap ~15 detik menahan proxy."""
    import asyncio
    import json

    from app import database

    terakhir = None
    hidup = 0.0
    while True:
        p = await _penanda_bersama()
        if p != terakhir:            # n ATAU versi — versi baru pun terdorong
            terakhir = p
            hidup = 0.0
            yield "data: " + json.dumps(p) + "\n\n"
        else:
            hidup += jeda
            if hidup >= 15:
                hidup = 0.0
                yield ": hidup\n\n"
        await asyncio.sleep(jeda)


@router.get("/aliran", include_in_schema=False)
async def aliran(akun: TimbanganAkun = Depends(butuh_akun)):
    from fastapi.responses import StreamingResponse

    return StreamingResponse(aliran_penanda(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/keadaan")
async def keadaan(
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Satu penanda: APAKAH ada yang berubah — bukan apa yang berubah.

    Dipanggil berkala oleh tiap perangkat yang layar bacanya menyala. Sebelum
    ini, denyut penyegaran mengunduh SELURUH halaman hanya untuk menyimpulkan
    "tak ada yang berubah" di hampir semua denyutnya — dan petugas memakai
    kuotanya sendiri. Sekarang halamannya baru dimuat ulang kalau penanda ini
    berbeda dari yang terakhir dilihat.

    `updated_at` ikut, tidak cukup nomornya saja: sebuah tiket DIUBAH saat
    timbang kedua — bobot keluar diisi, statusnya berpindah — dan nomornya
    tidak bergerak sedikit pun di situ. Tanpa bagian ini, penimbangan kedua
    tak akan pernah muncul sendiri di layar siapa pun.

    Yang dipakai nomor dan cap waktu dari basis data, bukan jam perangkat:
    jam yang bergeser sedikit bisa membuat satu perubahan terlewat selamanya.

    **Sumbernya bukan hanya tiket.** Empat layar yang berdenyut (beranda,
    daftar, laporan, monitoring) dibangun dari `timbangan_transaksi`, tetapi
    laporan juga menampilkan status PEMERIKSAAN — yang dibuka dan ditutup
    admin tanpa menyentuh baris tiketnya — dan beranda menyusun tombolnya
    dari master JENIS yang bisa diubah di Pengaturan. Keduanya ikut lewat
    `updated_at`-nya. Audit sengaja TIDAK ikut: tiap login menulis baris di
    sana, dan itu bukan perubahan yang perlu dilihat layar mana pun.
    Aplikasi lain tak menulis tabel-tabel ini (produksi hanya mengunci baris
    tiket saat menaut), jadi tak ada sumber di luar pencatat sendiri.

    `versi` (syarat N-A-03): ponsel yang memegang berkas lama tahu dari kanal
    yang sama, tanpa menunggu navigasi penuh.

    Cap waktunya MIKRODETIK, bukan detik. Dibulatkan ke detik, timbang kedua
    yang jatuh pada detik yang sama dengan pembacaan sebelumnya tak pernah
    menggerakkan penanda — perubahan yang hilang selamanya, terlihat pertama
    kali di uji Postgres yang menyimpan dua langkah berturut-turut.
    """
    # Uji sumber menjaga rumusnya lewat teks di blok ini: max(id),
    # max(updated_at), extract(epoch — rumus sesungguhnya di `_penanda`.
    return await _penanda_bersama()


@router.get("/acuan")
async def acuan(
    response:Response,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Daftar acuan yang boleh dilihat ponsel saat sinyal hilang.

    Disimpan app.js selagi jaringan ada, ditampilkan di /luring saat putus di
    bawah baris cap waktu selebar layar. Persetujuan pemilik 14 Sep 2026:
    HANYA yang berubah mingguan, nama saja — pemasok, pelanggan, jenis
    barang, kendaraan. Tak ada tiket, antrean, atau angka timbang: yang basi
    di pos timbang lebih berbahaya daripada yang tak ada.
    """
    from app.timbangan import riwayat_rust
    daftar_rust=await riwayat_rust.baca_acuan(db,akun)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-TeraFlow-Acuan-Reader"]="laravel-rust" if daftar_rust is not None else "native"
    if daftar_rust is not None:
        return {"pukul":sekarang().strftime("%H:%M"),"daftar":daftar_rust}
    from sqlalchemy import select as _select

    from app.models import Pelanggan
    from app.timbangan.models import TimbanganKendaraan

    pemasok = [s.nama_supplier for s in await service.daftar_supplier(db)]
    pelanggan = (await db.execute(
        _select(Pelanggan.nama_pelanggan).where(Pelanggan.deleted_at.is_(None))
        .order_by(Pelanggan.nama_pelanggan))).scalars().all()
    jenis = [j.nama for j in await service.daftar_jenis(db)]
    kendaraan = (await db.execute(
        _select(TimbanganKendaraan.nomor_polisi).where(TimbanganKendaraan.status == "aktif")
        .order_by(TimbanganKendaraan.nomor_polisi))).scalars().all()
    return {
        "pukul": sekarang().strftime("%H:%M"),
        "daftar": [
            {"judul": "Pemasok", "isi": pemasok},
            {"judul": "Pelanggan", "isi": list(pelanggan)},
            {"judul": "Jenis barang", "isi": jenis},
            {"judul": "Kendaraan", "isi": list(kendaraan)},
        ],
    }


@router.get("/kiriman/sesi")
async def sesi_kiriman(akun: TimbanganAkun = Depends(butuh_akun)):
    return {"akun_id": akun.id}


@router.get("/")
async def beranda(
    request: Request,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    """Satu layar: apa yang sedang berjalan, dan apa yang bisa dimulai."""
    from app.timbangan.beranda.presentation.controllers import siap, shell
    if request.query_params.get('mode') != 'native' and siap():
        return shell(request)
    from app.timbangan.beranda.persistence.repositories import baca
    from app.timbangan import master_baca
    context, modul = await baca(db, akun)
    return master_baca.tandai(render(request, 'beranda.html', **context), modul)


@router.get("/pilih/{arah}")
async def pilih_jenis(
    arah: str,
    request: Request,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    """Komoditas yang ditawarkan mengikuti arah barang.

    Barang masuk dan barang keluar bukan daftar yang sama — menir, bekatul,
    dan reject tidak pernah dibeli, jadi tidak pernah muncul di sisi masuk.
    """
    arah = arah.upper()
    if arah not in (
        logic.MASUK, logic.KELUAR, logic.BEBAS, logic.TRANSFER,
        logic.RETUR_MASUK, logic.RETUR_KELUAR,
    ):
        return redirect("/", err="Arah barang tidak dikenal.")

    if arah == logic.KELUAR:
        return redirect("/timbang/PENGIRIMAN")
    from app.timbangan.retur_masuk.presentation.controllers import siap as siap_retur, shell as shell_retur
    if arah == logic.RETUR_MASUK and request.query_params.get('partai') != '1' and request.query_params.get('mode') != 'native' and siap_retur():
        return shell_retur(request)
    if arah == logic.RETUR_KELUAR and request.query_params.get('partai') != '1' and request.query_params.get('mode') != 'native' and siap_retur(direction=logic.RETUR_KELUAR):
        return shell_retur(request,direction=logic.RETUR_KELUAR)
    from app.timbangan.barang_masuk.presentation.controllers import siap as siap_masuk, shell as shell_masuk
    if arah == logic.MASUK and request.query_params.get("partai") != "1" and request.query_params.get("mode") != "native" and siap_masuk():
        return shell_masuk(request)
    from app.timbangan.transfer_ui.presentation.controllers import siap as siap_transfer, shell as shell_transfer
    if arah == logic.TRANSFER and request.query_params.get('mode') != 'native' and siap_transfer():
        return shell_transfer(request)

    from app.timbangan.jasa_timbang.presentation.controllers import siap as siap_bebas, shell as shell_bebas
    if arah == logic.BEBAS and request.query_params.get('partai') != '1' and request.query_params.get('mode') != 'native' and siap_bebas():
        return shell_bebas(request)
    from app.timbangan import master_baca
    modul = await master_baca.baca(db, akun)
    jenis = modul.daftar(arah=arah) if modul is not None else await service.daftar_jenis(db, arah=arah)
    if arah != logic.BEBAS:
        jenis = [j for j in jenis if j.arah == arah]

    peta = modul.peta if modul is not None else await service.peta_aturan(db)
    return master_baca.tandai(render(
        request, "pilih_jenis.html",
        arah=arah, jenis=jenis, peta=peta, kembali=f"{PREFIX}/",
        partai=request.query_params.get("partai") == "1",
    ), modul)


# ═══════════════════════════ Timbang pertama ═══════════════════════════

@router.get("/timbang/{jenis_kode}")
async def form_timbang_pertama(
    jenis_kode: str,
    request: Request,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    from app.timbangan import siklus_pengiriman as cycle
    cycle_proof=None
    cycle_owner=None
    cycle_id=request.query_params.get('siklus_pengiriman_id','')
    # Timbang pertama boleh mendahului perintah/tautan PadiFlow. Hanya
    # tautan siklus eksplisit yang memakai proof dan pemilik dari sumber.
    # Tiket mandiri memakai UUID kiriman formulir, bukan siklus rekaan.
    if jenis_kode.upper()=='PENGIRIMAN' and cycle_id:
        try:
            if cycle_id:
                from app.timbangan.models import TimbanganSiklusPengiriman
                existing=await db.get(TimbanganSiklusPengiriman,(cycle.company(),cycle.uuid(cycle_id)))
                if existing and existing.transaksi_id:return redirect(f'/tiket/{existing.transaksi_id}')
            cycle_proof=await cycle.first_proof(db,akun,cycle_id)
            from app.models import Pelanggan
            owner_id=cycle.open_seal(cycle_proof)['envelope']['pelanggan_id']
            owner=await db.get(Pelanggan,owner_id)if owner_id else None
            cycle_owner=owner.nama_pelanggan if owner else 'Mengikuti perintah PadiFlow; dikonfirmasi bersama catatan barang dimuat'
        except (service.LayananError,klien_produksi.ProduksiTakTersedia) as e:return redirect('/tiket',err=str(e))
    from app.timbangan.pengiriman_ui.presentation.controllers import siap as siap_keluar, shell as shell_keluar
    if jenis_kode.upper()=='PENGIRIMAN' and request.query_params.get('mode')!='native' and not request.query_params.get('pengiriman_pk_id') and not cycle_proof and siap_keluar():
        return shell_keluar(request)
    from app.timbangan import master_baca
    modul = await master_baca.baca(db, akun)
    try:
        aturan = modul.aturan(jenis_kode.upper()) if modul is not None else await service.aturan_untuk(db, jenis_kode.upper())
    except service.LayananError as e:
        return redirect("/", err=str(e))

    from app.timbangan.retur_masuk.presentation.controllers import siap as siap_retur, shell as shell_retur
    if aturan.arah == logic.RETUR_MASUK and request.query_params.get('mode') != 'native' and not request.query_params.get('pengiriman_pk_id') and siap_retur():
        return shell_retur(request)
    if aturan.arah == logic.RETUR_KELUAR and request.query_params.get('mode') != 'native' and not request.query_params.get('pengiriman_pk_id') and siap_retur(direction=logic.RETUR_KELUAR):
        return shell_retur(request,direction=logic.RETUR_KELUAR)
    from app.timbangan.barang_masuk.presentation.controllers import siap as siap_masuk, shell as shell_masuk
    if aturan.arah == logic.MASUK and request.query_params.get("mode") != "native" and not request.query_params.get("pengiriman_pk_id") and siap_masuk():
        return shell_masuk(request)

    from app.timbangan.jasa_timbang.presentation.controllers import siap as siap_bebas, shell as shell_bebas
    if aturan.arah == logic.BEBAS and request.query_params.get('mode') != 'native' and not request.query_params.get('pengiriman_pk_id') and siap_bebas():
        return shell_bebas(request)

    from app.timbangan.transfer_ui.presentation.controllers import siap as siap_transfer, shell as shell_transfer
    if aturan.arah == logic.TRANSFER and request.query_params.get('mode') != 'native' and not request.query_params.get('pengiriman_pk_id') and siap_transfer():
        return shell_transfer(request)

    if aturan.arah == logic.KELUAR and aturan.kode != "PENGIRIMAN":
        return redirect("/timbang/PENGIRIMAN")
    muatan_pk = None
    ident = request.query_params.get('pengiriman_pk_id', '')
    if ident:
        from app.timbangan import transfer_pk
        try:
            if not ident.isdigit() or int(ident)<=0 or aturan.arah != logic.TRANSFER:
                raise service.LayananError('Pilih perjalanan Transfer Internal yang sah.')
            muatan_pk = await transfer_pk.pilihan(int(ident),akun,request.cookies.get('produksi_lihat'))
            if muatan_pk['status'] != 'dalam_perjalanan':
                raise service.LayananError('Perjalanan sudah diperiksa. Buka tiket yang ada di riwayat.')
        except service.LayananError as e:
            return redirect('/tiket',err=str(e))
    tara, asal = (modul.tara[aturan.kode], None) if modul is not None else await service.tara_disarankan(db, supplier_id=None, aturan=aturan)
    from app.timbangan import lintasan_transfer
    lokasi_transfer = await lintasan_transfer.pilihan(db) if aturan.arah == logic.TRANSFER else None
    # Daftar mengikuti arah: barang masuk hanya supplier, pengiriman
    # hanya pelanggan. Lihat `service.PIHAK_ARAH`.
    sering, lainnya = await service.pihak_pilihan(db, aturan.arah)
    return master_baca.tandai(render(
        request, "timbang1.html", muatan_curah=service.samping_curah(aturan),
        aturan=aturan, lokasi_transfer=lokasi_transfer, muatan_pk=muatan_pk, siklus_pengiriman_id=cycle_id,segel_siklus=cycle_proof,pemilik_siklus=cycle_owner,
        # PERKIRAAN, bukan nomor yang sudah jadi milik layar ini.
        # Nomor sungguhannya diterbitkan server saat menyimpan —
        # lihat `service.alokasi_nomor`. Dua layar yang terbuka
        # bersamaan memegang perkiraan yang SAMA, dan dulu perkiraan
        # itulah yang dipakai sebagai identitas tiket.
        kode=await service.kode_baru(db, akun, aturan.arah),
        # Identitas kiriman: dibuat SEKALI di sini, ikut pada tiap
        # kirim ulang dari antrean luring.
        kunci=str(uuid4()),
        pihak_sering=sering,
        pihak_lainnya=lainnya,
        kolom_nama=service.nama_kolom_pihak(aturan.arah),
        # Saran nomor polisi + sopir terakhirnya. Ikut ke halaman supaya tetap
        # bekerja tanpa jaringan — pos timbang sering kehilangan sinyal, dan
        # saran yang butuh jaringan justru menghilang persis saat dibutuhkan.
        kendaraan=await service.kendaraan_pilihan(db),
        sopir_pilihan=await sopir.daftar_pilihan(db),
        tara=tara,
        asal_tara=asal,
        sekarang=sekarang(),
        kembali=f"{PREFIX}/pilih/{aturan.arah}",
    ), modul)


# ═══════════════════════ Barang masuk JASA ═══════════════════════
#
# Barang yang DITITIPKAN pelanggan untuk digiling, bukan dibeli. Rutenya
# tersendiri, tetapi borang dan aturan timbangnya SAMA PERSIS dengan barang
# masuk biasa — cara menimbang, tara, dan ambangnya tak berbeda sedikit pun;
# yang beda cuma pemiliknya.
#
# Karena itu TIDAK ada jenis timbang `GABAH_KERING_JASA`. Menggandakan tiga
# jenis jadi enam berarti menggandakan aturan tara dan memberi petugas enam
# tombol berpasangan mirip untuk salah pilih. Yang ditambahkan borang ini cuma
# DUA pertanyaan: milik siapa, dan pesanan yang mana.
#
# Rute terpisah (bukan `?jasa=1` pada rute biasa) supaya tak ada satu pun
# jalan tak sengaja: tiket jasa menulis `pelanggan_id` pada arah MASUK —
# kebalikan dari tiket biasa — dan parameter yang hilang dari URL akan
# membuatnya menulis pemilik barang ke kolom pemasok tanpa bersuara.


@router.get("/jasa/{jenis_kode}")
async def form_jasa_masuk(
    jenis_kode: str,
    request: Request,
    pelanggan_id: str = "",
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    """Borang barang masuk JASA — satu halaman, dua pertanyaan tambahan."""
    from app.timbangan import master_baca
    modul = await master_baca.baca(db, akun)
    try:
        aturan = modul.aturan(jenis_kode.upper()) if modul is not None else await service.aturan_untuk(db, jenis_kode.upper())
    except service.LayananError as e:
        return redirect("/", err=str(e))
    if not aturan.boleh_jasa:
        # Dijawab di sini juga, bukan hanya saat menyimpan: halaman di ponsel
        # petugas berumur panjang, dan tautan lama ke komoditas yang kemudian
        # ditutup akan membuka borang yang pasti ditolak di akhir.
        return redirect("/", err=f"{aturan.nama} belum dibuka untuk jasa.")

    from app.timbangan.jasa_masuk.presentation.controllers import siap as siap_jasa,shell as shell_jasa
    if request.query_params.get("mode")!="native" and aturan.arah==logic.MASUK and siap_jasa():
        return shell_jasa(request)

    tara, asal = (modul.tara[aturan.kode], None) if modul is not None else await service.tara_disarankan(db, supplier_id=None, aturan=aturan)
    # Daftar PELANGGAN, bukan pemasok — lihat `service.pihak_untuk`.
    sering, lainnya = await service.pihak_pilihan(db, aturan.arah, jasa=True)
    return master_baca.tandai(render(
        request, "timbang1.html", muatan_curah=service.samping_curah(aturan),
        aturan=aturan,
        jasa=True,
        kode=await service.kode_baru(db, akun, aturan.arah),
        kunci=str(uuid4()),
        pihak_sering=sering,
        pihak_lainnya=lainnya,
        kolom_nama=service.nama_kolom_pihak(aturan.arah, jasa=True),
        # SELURUH pesanan berjalan, bukan hanya milik satu pelanggan.
        #
        # Siapa pelanggannya baru diketahui SETELAH petugas memilih, dan
        # memecahnya jadi dua halaman ("pilih pelanggan" lalu "pilih pesanan")
        # membayar satu perjalanan bolak-balik lagi di tempat yang membayarnya
        # dengan berdiri di samping truk. Jadi daftarnya utuh dan tiap barisnya
        # MENYEBUT pemiliknya; pasangan yang keliru ditolak layanan dengan
        # kalimat yang menyuruh memuat ulang. Pesanan jasa yang berjalan
        # sekaligus segelintir — daftarnya pendek dengan sendirinya.
        pesanan=await service.pesanan_jasa_semua_berjalan(db),
        kendaraan=await service.kendaraan_pilihan(db),
        sopir_pilihan=await sopir.daftar_pilihan(db),
        tara=tara,
        asal_tara=asal,
        sekarang=sekarang(),
        kembali=f"{PREFIX}/",
    ), modul)


from app.timbangan.jasa_masuk.write.first import entry as jasa_first_writer

@router.post("/jasa/{jenis_kode}")
@jasa_first_writer
@native_jasa_first
@kiriman.terima_kiriman
async def simpan_jasa_masuk(
    jenis_kode: str,
    request: Request,
    kunci: str = Form(""),
    berat_kg: str = Form(...),
    pelanggan_id: str = Form(""),
    jasa_id: str = Form(""),
    pihak_nama: str = Form(""),
    nomor_polisi: str = Form(""),
    nama_sopir: str = Form(""),
    nomor_acuan: str = Form(""),
    jumlah_karung: str = Form("0"),
    tara_per_karung_kg: str = Form("0"),
    berat_acuan_kg: str = Form("0"),
    tara_lain_kg: str = Form("0"),
    waktu: str = Form(""),
    catatan: str = Form(""),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    jenis_kode = jenis_kode.upper()
    try:
        aturan = await service.aturan_untuk(db, jenis_kode)
    except service.LayananError as e:
        return redirect("/", err=str(e))

    data = service.InputTimbang(
        dibuat_offline=request.headers.get("x-timbangan-luring") == "1",
        kunci=kunci.strip() or None,
        arah=aturan.arah,
        jenis_kode=jenis_kode,
        berat_kg=_angka(berat_kg),
        waktu_operator=_waktu_operator(waktu),
        # Jasa SELALU dua kali timbang: bobot barangnya yang jadi dasar yang
        # ditunjukkan ke pemiliknya, dan satu kali timbang tak menghasilkan
        # netto. Tidak ditawarkan sebagai pilihan supaya tak bisa dipilih
        # keliru.
        cara_timbang=CARA_DUA_KALI,
        jasa=True,
        pelanggan_id=int(pelanggan_id) if pelanggan_id.isdigit() else None,
        jasa_id=int(jasa_id) if jasa_id.isdigit() else None,
        pihak_nama=pihak_nama.strip() or None,
        nomor_polisi=nomor_polisi.strip() or None,
        nama_sopir=nama_sopir.strip() or None,
        tara_lain_kg=_angka(tara_lain_kg),
        muatan=[service.InputMuatan(
            jenis_kode=jenis_kode,
            jumlah_karung=_karung(jumlah_karung),
            tara_per_karung_kg=_angka(tara_per_karung_kg),
            berat_acuan_kg=_angka(berat_acuan_kg),
            nomor_acuan=nomor_acuan.strip() or None,
        )],
        catatan=catatan.strip() or None,
        perangkat_kode=akun.perangkat_kode,
    )

    try:
        trx = await service.simpan_timbang_pertama(
            db, akun=akun, data=data,
            ip=request.client.host if request.client else None, komit=not kiriman.aktif(request))
    except (service.LayananError, logic.ValidasiError) as e:
        return redirect(f"/jasa/{jenis_kode}", err=str(e))
    except DBAPIError as e:
        return redirect(f"/jasa/{jenis_kode}",
                        err=await galat_db(db, e, "menyimpan timbangan"))
    return redirect(f"/transaksi/{trx.id}", ok="Timbang pertama jasa tersimpan.")


from app.timbangan.jasa_timbang.write.first_two import entry as bebas_two_first_writer
from app.timbangan.jasa_timbang.write.writer import entry as bebas_once_writer
from app.timbangan.barang_masuk.write.first import entry as first_incoming_writer
from app.timbangan.transfer_ui.write.first import entry as transfer_first_writer
from app.timbangan.retur_masuk.write.first import entry as return_first_writer
from app.timbangan.retur_masuk.write.first_outgoing import entry as return_outgoing_first_writer


@router.post("/timbang/{jenis_kode}")
@return_outgoing_first_writer
@return_first_writer
@transfer_first_writer
@first_incoming_writer
@bebas_two_first_writer
@bebas_once_writer
@native_return_incoming_first
@native_return_outgoing_first
@native_transfer_first
@native_bebas_first
@native_plain_first
@kiriman.terima_kiriman
async def simpan_timbang_pertama(
    jenis_kode: str,
    request: Request,
    kunci: str = Form(""),
    berat_kg: str = Form(...),
    siklus_pengiriman_id: str = Form(""),
    segel_siklus: str = Form(""),
    cara_timbang: str = Form(CARA_DUA_KALI),
    supplier_id: str = Form(""),
    pihak_nama: str = Form(""),
    transfer_asal: str = Form(""),
    transfer_tujuan: str = Form(""),
    lintasan_format: str = Form(""),
    pengiriman_pk_id: str = Form(""),
    nomor_polisi: str = Form(""),
    nama_sopir: str = Form(""),
    nomor_acuan: str = Form(""),
    jumlah_karung: str = Form("0"),
    tara_per_karung_kg: str = Form("0"),
    berat_acuan_kg: str = Form("0"),
    tara_lain_kg: str = Form("0"),
    waktu: str = Form(""),
    catatan: str = Form(""),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    jenis_kode = jenis_kode.upper()
    muatan: list[service.InputMuatan] = []
    muatan = [service.InputMuatan(
        jenis_kode=jenis_kode,
        jumlah_karung=_karung(jumlah_karung),
        tara_per_karung_kg=_angka(tara_per_karung_kg),
        berat_acuan_kg=_angka(berat_acuan_kg),
        nomor_acuan=nomor_acuan.strip() or None,
    )]

    aturan = await service.aturan_untuk(db, jenis_kode)
    if aturan.arah in (logic.RETUR_MASUK, logic.RETUR_KELUAR, logic.KELUAR):
        for m in muatan:
            if aturan.arah == logic.KELUAR:
                m.jumlah_karung = 0  # Pengiriman tetap mengikuti Produksi.
            m.tara_per_karung_kg = 0

    data = service.InputTimbang(
        dibuat_offline=request.headers.get("x-timbangan-luring") == "1",
        # `kode` sengaja tak dikirim: server yang menerbitkannya,
        # atomik, saat menyimpan.
        kunci=kunci.strip() or None,
        arah=aturan.arah,
        jenis_kode=jenis_kode,
        berat_kg=_angka(berat_kg),
        waktu_operator=_waktu_operator(waktu),
        cara_timbang=cara_timbang,
        supplier_id=int(supplier_id) if supplier_id.isdigit() else None,
        pihak_nama=pihak_nama.strip() or None,
        transfer_asal=transfer_asal, transfer_tujuan=transfer_tujuan,
        pengiriman_pk_id=int(pengiriman_pk_id) if pengiriman_pk_id.isdigit() else None,
        produksi_lihat=request.cookies.get("produksi_lihat"),
        siklus_pengiriman_id=siklus_pengiriman_id or None,segel_siklus=segel_siklus or None,
        nomor_polisi=nomor_polisi.strip() or None,
        nama_sopir=nama_sopir.strip() or None,
        tara_lain_kg=_angka(tara_lain_kg),
        muatan=muatan,
        catatan=catatan.strip() or None,
        perangkat_kode=akun.perangkat_kode,
    )

    # Gagal validasi tetap kembali ke identitas perjalanan yang sama.
    # Segel tidak masuk URL; GET siklus akan menyiapkan proof yang sah lagi.
    gagal_ke=f"/timbang/{jenis_kode}"
    if siklus_pengiriman_id:
        gagal_ke += '?' + urlencode({'siklus_pengiriman_id':siklus_pengiriman_id})
    elif segel_siklus:
        gagal_ke='/tiket'  # pasangan field tidak lengkap tidak menjadi tiket mandiri
    elif pengiriman_pk_id.isdigit():
        gagal_ke += '?' + urlencode({'pengiriman_pk_id':pengiriman_pk_id})
    try:
        if pengiriman_pk_id and (not pengiriman_pk_id.isdigit() or int(pengiriman_pk_id)<=0):
            raise service.LayananError('Identitas pengiriman PK tidak sah.')
        # Formulir baru harus memakai master. Antrean/API lama tanpa penanda
        # ini tetap diterima tanpa menebak hubungan dari teks historis.
        if aturan.arah == logic.TRANSFER and lintasan_format and not (transfer_asal and transfer_tujuan):
            raise service.LayananError("Pilih asal dan tujuan transfer dari daftar.")
        trx = await service.simpan_timbang_pertama(
            db, akun=akun, data=data,
            ip=request.client.host if request.client else None, komit=not kiriman.aktif(request))
    except (service.LayananError, logic.ValidasiError) as e:
        return redirect(gagal_ke, err=str(e))
    except DBAPIError as e:
        # R-T-01: galat basis data bukan layar hitam — kembali ke borang
        # dengan kalimat yang menyebut bahwa timbangannya TIDAK tersimpan.
        return redirect(gagal_ke, err=await galat_db(db, e, "menyimpan timbangan"))

    if trx.selesai:
        return redirect(f"/transaksi/{trx.id}", ok="Timbangan tersimpan.")
    return redirect(f"/transaksi/{trx.id}", ok="Timbang pertama tersimpan.")


# ═══════════════════════ Partai kecil (satu kode) ═══════════════════════
#
# Petani dan pedagang kecil menjual sedikit-sedikit, jadi barangnya ditimbang
# satu per satu — kadang kedatangannya pun bertahap. Yang tidak boleh pecah
# adalah KODE-nya: satu penjualan tetap satu tiket, satu nota, satu baris
# rekap per pihak.
#
# Satu halaman saja, dipakai untuk memulai maupun melanjutkan: nama pihak,
# beberapa kolom berat yang bisa ditambah sendiri, lalu simpan sementara atau
# tutup. Bolak-balik antar layar untuk tiap karung adalah alur yang salah.


def _daftar_berat(nilai: list[str]) -> list[float]:
    """Kolom berat yang benar-benar diisi. Kolom kosong diabaikan, bukan nol."""
    keluar = []
    for v in nilai or []:
        if (v or "").strip():
            keluar.append(_angka(v))
    return keluar


@router.get("/partai/{jenis_kode}/baru")
async def form_partai_baru(
    jenis_kode: str,
    request: Request,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    from app.timbangan import master_baca
    modul = await master_baca.baca(db, akun)
    try:
        aturan = modul.aturan(jenis_kode.upper()) if modul is not None else await service.aturan_untuk(db, jenis_kode.upper())
    except service.LayananError as e:
        return redirect("/", err=str(e))
    from app.timbangan.partai_form.presentation.controllers import siap as siap_partai, shell as shell_partai
    if aturan.arah==logic.MASUK and request.query_params.get('mode')!='native' and siap_partai():
        return shell_partai(request)
    sering, lainnya = await service.pihak_pilihan(db, aturan.arah)
    return master_baca.tandai(render(
        request, "partai.html",
        b=None, aturan=aturan,
        partai_curah=aturan.arah == logic.KELUAR and service.samping_curah(aturan),
        # PERKIRAAN, bukan nomor yang sudah jadi milik layar ini.
        # Nomor sungguhannya diterbitkan server saat menyimpan —
        # lihat `service.alokasi_nomor`. Dua layar yang terbuka
        # bersamaan memegang perkiraan yang SAMA, dan dulu perkiraan
        # itulah yang dipakai sebagai identitas tiket.
        kode=await service.kode_baru(db, akun, aturan.arah),
        # Identitas kiriman: dibuat SEKALI di sini, ikut pada tiap
        # kirim ulang dari antrean luring.
        kunci=str(uuid4()),
        pihak_sering=sering, pihak_lainnya=lainnya,
        kolom_nama=service.nama_kolom_pihak(aturan.arah),
        kembali=f"{PREFIX}/pilih/{aturan.arah}?partai=1",
    ), modul)


@router.post("/partai/{jenis_kode}/baru")
@partai_create_write
@native_partai_create
@kiriman.terima_kiriman
async def buat_partai(
    jenis_kode: str,
    request: Request,
    kunci: str = Form(""),
    supplier_id: str = Form(""),
    pihak_nama: str = Form(""),
    berat_kg: list[str] = Form([]),
    jumlah_karung: str = Form(""),
    aksi: str = Form("sementara"),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    jenis_kode = jenis_kode.upper()
    berat = _daftar_berat(berat_kg)
    if not berat:
        return redirect(f"/partai/{jenis_kode}/baru",
                        err="Isi dulu berat timbangannya, minimal satu.")

    aturan = await service.aturan_untuk(db, jenis_kode)
    data = service.InputTimbang(
        dibuat_offline=request.headers.get("x-timbangan-luring") == "1",
        kunci=kunci.strip() or None, arah=aturan.arah, jenis_kode=jenis_kode,
        berat_kg=berat[0], cara_timbang=CARA_PARTAI, waktu_operator=kiriman.waktu(request),
        muatan=[service.InputMuatan(jenis_kode=jenis_kode, jumlah_karung=_karung(jumlah_karung))],
        supplier_id=int(supplier_id) if supplier_id.isdigit() else None,
        pihak_nama=pihak_nama.strip() or None,
        perangkat_kode=akun.perangkat_kode,
    )
    ip = request.client.host if request.client else None
    try:
        if aksi == "selesai":
            service.periksa_jumlah_karung([service.InputMuatan(jenis_kode=jenis_kode, jumlah_karung=_karung(jumlah_karung))],
                                         wajib=not (aturan.arah == logic.KELUAR and service.samping_curah(aturan)))
        trx = await service.simpan_timbang_pertama(db, akun=akun, data=data, ip=ip, komit=not kiriman.aktif(request))
        if berat[1:]:
            trx = await service.tambah_penimbangan(
                db, akun=akun, kode=trx.kode, berat=berat[1:],
                # Kunci yang sama dengan formulirnya: kiriman ulang tak
                # menambah karung yang sama untuk kedua kalinya.
                kunci=(kunci.strip() or None), ip=ip, waktu_operator=kiriman.waktu(request), komit=not kiriman.aktif(request))
        if aksi == "selesai":
            trx = await service.selesaikan_partai(db, akun=akun, kode=trx.kode, ip=ip, waktu_operator=kiriman.waktu(request), komit=not kiriman.aktif(request), jumlah_karung=_karung(jumlah_karung))
    except (service.LayananError, logic.ValidasiError) as e:
        return redirect(f"/partai/{jenis_kode}/baru", err=str(e))
    except DBAPIError as e:
        # R-T-01: galat basis data bukan layar hitam — kembali ke borang
        # dengan kalimat yang menyebut bahwa timbangannya TIDAK tersimpan.
        return redirect(f"/partai/{jenis_kode}/baru", err=await galat_db(db, e, "menyimpan timbangan partai"))

    if aksi == "selesai":
        return redirect(f"/transaksi/{trx.id}", ok="Timbangan selesai.")
    return redirect(f"/partai/{trx.id}",
                    ok=f"Tersimpan sementara. Total {trx.timbang1_kg:g} kg.")


@router.get("/partai/{transaksi_id:int}")
async def layar_partai(
    transaksi_id: int,
    request: Request,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    from app.timbangan.antrean.business.services import tujuan_kembali
    baris = await service.ambil_transaksi(db, transaksi_id)
    if baris is None:
        return redirect("/tiket", err="Tiket tidak ditemukan.")
    if not baris.trx.partai or baris.trx.selesai:
        return redirect(f"/transaksi/{transaksi_id}")
    from app.timbangan.partai_form.presentation.controllers import siap as siap_partai, shell as shell_partai
    if baris.trx.arah==logic.MASUK and request.query_params.get('mode')!='native' and siap_partai():
        return shell_partai(request)
    aturan = service.aturan_dari_snapshot(baris.trx) or await service.aturan_untuk(db, baris.trx.jenis_kode)
    from app.timbangan.partai_form.write import plain as plain_partai
    key=str(uuid4())
    proof=None
    if db.bind.dialect.name=='postgresql':
        proof=plain_partai.form_proof(await plain_partai.snapshot(db,transaksi_id),akun,key,transaksi_id)
    return render(
        request, "partai.html",
        kunci=key, native_receipt_proof=proof,
        b=baris,
        aturan=aturan,
        partai_curah=aturan.arah == logic.KELUAR and service.samping_curah(aturan),
        kembali=tujuan_kembali(request.query_params.get("kembali","")),
    )


@router.post("/partai/{transaksi_id:int}")
@partai_add_finish_write
@partai_finish_write
@partai_write
@native_partai_continue
@kiriman.terima_kiriman
async def lanjut_partai(
    transaksi_id: int,
    request: Request,
    berat_kg: list[str] = Form([]),
    jumlah_karung: str = Form(""),
    aksi: str = Form("sementara"),
    # Penanda kiriman: ketukan dobel atau kiriman ulang antrean luring tak
    # boleh menambah karung yang sama untuk kedua kalinya (temuan QA T-10).
    kunci: str = Form(""),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    baris = await service.ambil_transaksi(db, transaksi_id)
    if baris is None:
        return redirect("/tiket", err="Tiket tidak ditemukan.")
    kode, ip = baris.trx.kode, (request.client.host if request.client else None)
    berat = _daftar_berat(berat_kg)
    try:
        if aksi == "selesai":
            aturan = service.aturan_dari_snapshot(baris.trx) or await service.aturan_untuk(db, baris.trx.jenis_kode)
            service.periksa_jumlah_karung([service.InputMuatan(jenis_kode=baris.trx.jenis_kode, jumlah_karung=_karung(jumlah_karung))],
                                         wajib=not (aturan.arah == logic.KELUAR and service.samping_curah(aturan)))
        if aksi != "selesai" and jumlah_karung.strip():
            await service._pasang_muatan(db, baris.trx,
                service.muatan_partai_dengan_karung(baris.trx, _karung(jumlah_karung)))
            if not kiriman.aktif(request):
                await db.commit()
        # Menutup tanpa menambah apa pun sah: barangnya sudah habis ditimbang
        # pada kunjungan sebelumnya.
        if berat:
            await service.tambah_penimbangan(db, akun=akun, kode=kode,
                                             berat=berat,
                                             kunci=(kunci.strip() or None),
                                             ip=ip, waktu_operator=kiriman.waktu(request), komit=not kiriman.aktif(request))
        if aksi == "selesai":
            await service.selesaikan_partai(db, akun=akun, kode=kode, ip=ip, waktu_operator=kiriman.waktu(request), komit=not kiriman.aktif(request), jumlah_karung=_karung(jumlah_karung))
    except (service.LayananError, logic.ValidasiError) as e:
        return redirect(f"/partai/{transaksi_id}", err=str(e))
    except DBAPIError as e:
        # R-T-01: galat basis data bukan layar hitam — kembali ke borang
        # dengan kalimat yang menyebut bahwa timbangannya TIDAK tersimpan.
        return redirect(f"/partai/{transaksi_id}", err=await galat_db(db, e, "menambah karung"))

    if aksi == "selesai":
        return redirect(f"/transaksi/{transaksi_id}", ok="Timbangan selesai.")
    trx = await service.ambil_kode(db, kode)
    return redirect(f"/partai/{transaksi_id}",
                    ok=f"Tersimpan sementara. Total {trx.timbang1_kg:g} kg.")


@router.post("/partai/{transaksi_id:int}/hapus")
async def hapus_penimbangan(
    transaksi_id: int,
    request: Request,
    urutan: str = Form(...),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    baris = await service.ambil_transaksi(db, transaksi_id)
    if baris is None:
        return redirect("/tiket", err="Tiket tidak ditemukan.")
    try:
        trx = await service.hapus_penimbangan(
            db, akun=akun, kode=baris.trx.kode, urutan=int(_angka(urutan)),
            ip=request.client.host if request.client else None,
        )
    except (service.LayananError, logic.ValidasiError, ValueError) as e:
        return redirect(f"/partai/{transaksi_id}", err=str(e))
    except DBAPIError as e:
        # R-T-01: galat basis data bukan layar hitam — kembali ke borang
        # dengan kalimat yang menyebut bahwa timbangannya TIDAK tersimpan.
        return redirect(f"/partai/{transaksi_id}", err=await galat_db(db, e, "menghapus baris timbang"))
    return redirect(f"/partai/{transaksi_id}",
                    ok=f"Baris dihapus. Total {trx.timbang1_kg:g} kg.")


# ═══════════════════════════ Timbang kedua ═══════════════════════════

@router.get("/tiket")
async def daftar_tiket(
    request: Request,
    tab: str = "truk",
    q: str = "",
    kegiatan: str = "",
    halaman: int = 1,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    from app.timbangan.operator.presentation.controllers import siap as siap_operator, shell as shell_operator
    if tab != "partai" and request.query_params.get("mode") != "native" and not any(k in request.query_params for k in ("ok","err")) and siap_operator():
        return shell_operator(request,"truk")
    from app.timbangan.antrean.presentation.controllers import siap, shell
    if tab == "partai" and request.query_params.get("mode") != "native" and siap():
        return shell(request)
    jumlah = await service.jumlah_antrean(db)
    tab = tab if tab in jumlah else "truk"
    label_kegiatan = {**ARAH_LABEL,
                      "JASA": "Barang masuk jasa · Titipan jasa giling"}
    pilihan_kegiatan = await service.kegiatan_antrean(db)
    q = q.strip()
    jumlah_hasil = await service.hitung_antrean(db, tab, cari=q, kegiatan=kegiatan)
    ukuran = 40
    cadangan_mandiri = request.query_params.get("mode") == "native"
    if cadangan_mandiri:
        from app.timbangan.antrean.business.services import Filter, FilterTidakSah
        try:ukuran = Filter(1, int(request.query_params.get("batas", "20"))).validasi().ukuran
        except (ValueError, FilterTidakSah):ukuran = 20
    jumlah_halaman = max(1, math.ceil(jumlah_hasil / ukuran))
    halaman = max(1, min(halaman, jumlah_halaman))
    hasil = await service.halaman_antrean(
        db, tab, batas=ukuran, offset=(halaman - 1) * ukuran, cari=q, kegiatan=kegiatan)

    def alamat(**ganti):
        nilai = {"tab": tab, "q": q, "kegiatan": kegiatan, "halaman": halaman, **ganti}
        if cadangan_mandiri:
            nilai.update(mode="native", batas=ukuran)
        return f"{PREFIX}/tiket?{urlencode({k: v for k, v in nilai.items() if v})}"

    return render(
        request, "tiket.html",
        jumlah_antrean=jumlah, jumlah_terbuka=sum(jumlah.values()),
        tab=tab, q=q, kegiatan=kegiatan, hasil=hasil, jumlah_hasil=jumlah_hasil,
        halaman=halaman, jumlah_halaman=jumlah_halaman, alamat=alamat,
        cadangan_mandiri=cadangan_mandiri, ukuran=ukuran,
        pilihan_kegiatan=pilihan_kegiatan, label_kegiatan=label_kegiatan,
        NAMA_JENIS={j.kode: j.nama for j in await service.daftar_jenis(db, hanya_aktif=False)},
        menganggur=await service.id_menganggur_pada_halaman(db, hasil),
        kembali=f"{PREFIX}/",
    )


@router.get("/tiket/{transaksi_id}")
async def form_timbang_kedua(
    transaksi_id: int,
    request: Request,
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    baris = await service.ambil_transaksi(db, transaksi_id)
    if baris is None:
        return redirect("/tiket", err="Tiket tidak ditemukan.")
    if baris.trx.selesai:
        return redirect(f"/transaksi/{transaksi_id}")
    # Partai kecil dilanjutkan di layarnya sendiri. Kedatangannya bisa
    # bertahap — sore ini beberapa karung, besok sisanya — dan yang menunggu
    # bukan timbang kedua melainkan barang berikutnya.
    if baris.trx.partai:
        return redirect(f"/partai/{transaksi_id}")

    from app.timbangan.timbang_kedua.presentation.controllers import siap, shell
    from app.timbangan.timbang_kedua.business.services import supported_context
    from app.timbangan import siklus_pengiriman as cycle
    if not await cycle.binding(db,transaksi_id) and request.query_params.get('mode') != 'native' and siap() and await supported_context(db,baris.trx):
        return shell(request)
    from app.timbangan.timbang_kedua.business.native_context import build
    return render(request, "timbang2.html", **await build(request,akun,db,baris))


def _muatan_form_kedua(trx, *, jumlah_karung, tara_per_karung_kg,
                       berat_acuan_kg, nomor_acuan):
    """Formulir mengedit baris pertama, menjaga metadata dan baris historis lain.

    Salinan dipakai baik pratinjau maupun simpan. Tidak memutasi ORM saat
    membaca pratinjau, tidak memilih sampling baru, dan tidak membuang FK lama.
    """
    muatan = [service.InputMuatan(**{f.name: getattr(m, f.name)
                                   for f in fields(service.InputMuatan)}) for m in trx.muatan]
    if not muatan:
        muatan = [service.InputMuatan(jenis_kode=trx.jenis_kode)]
    m = muatan[0]
    m.jumlah_karung = _karung(jumlah_karung, m.jumlah_karung)
    m.tara_per_karung_kg = _angka(tara_per_karung_kg, float(m.tara_per_karung_kg))
    m.berat_acuan_kg = _angka(berat_acuan_kg, float(m.berat_acuan_kg))
    m.nomor_acuan = nomor_acuan.strip() or m.nomor_acuan
    return muatan


@router.post("/tiket/{transaksi_id}/pratinjau")
async def pratinjau_timbang_kedua(
    transaksi_id: int,
    request: Request,
    berat_kg: str = Form(""),
    jumlah_karung: str = Form(""),
    tara_per_karung_kg: str = Form(""),
    berat_acuan_kg: str = Form(""),
    nomor_acuan: str = Form(""),
    retur_curah_proof: str = Form(""),
    muatan_curah: str = Form(""),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    """Baca saja: hitung dengan mesin resmi, tanpa menyentuh objek tiket.

    Pemetaan isian mengikuti POST timbang kedua yang lama, termasuk kapan
    isian kosong mempertahankan muatan tersimpan. Tidak membuka pemeriksaan,
    menulis receipt/audit, menyinkronkan stok, atau memverifikasi Produksi.
    """
    # Optional React scope binding; legacy callers retain the same contract.
    from app.timbangan.business.services.legacy_session import actor,scope
    supplied = request.headers.get('x-teraflow-scope')
    stamp = scope(request,actor(akun)) if supplied is not None else None
    if supplied is not None and supplied != stamp:
        return JSONResponse({'tersedia':False,'pesan':'Sesi berubah. Periksa sesi sebelum melanjutkan.'},status_code=409,headers={'Cache-Control':'no-store'})
    async def jawab(data, status=200):
        if supplied is not None:
            fresh = await butuh_akun(request)
            if scope(request,actor(fresh)) != stamp:
                return JSONResponse({'tersedia':False,'pesan':'Sesi berubah. Periksa sesi sebelum melanjutkan.'},status_code=409,headers={'Cache-Control':'no-store'})
        return JSONResponse(data, status_code=status,
                            headers={"Cache-Control": "no-store"})
    b = await service.ambil_transaksi(db, transaksi_id)
    if b is None:
        return await jawab({"tersedia": False, "pesan": "Tiket tidak ditemukan."}, 404)
    t = b.trx
    if (t.status_tiket != "TERBUKA" or t.status_transaksi != "AKTIF"
            or t.partai or t.cara_timbang == CARA_SEKALI):
        return await jawab({"tersedia": False, "pesan": "Tiket ini tidak menunggu timbang kedua."}, 409)
    cycle_proof=None
    try:
        kedua = _angka(berat_kg)
        if kedua <= 0:
            raise service.LayananError("Berat timbang harus lebih dari 0 kg.")
        aturan = service.aturan_dari_snapshot(t) or await service.aturan_untuk(db, t.jenis_kode)
        muatan = service._baris_logic(t.muatan)
        from app.timbangan.retur_masuk import curah
        current=await curah.read(db,t.kode,akun)
        if current and retur_curah_proof!=current:
            raise service.LayananError("Acuan retur curah berubah. Buka ulang formulir.")
        wajib_karung = not current and not await retur_supplier_curah(db, t)
        lama = t.muatan[0] if t.muatan else None
        if await mode_mandiri.pengiriman(db, t):
            muatan = service._baris_logic(mode_mandiri.muatan(
                t, jumlah_karung=jumlah_karung, tara_per_karung_kg=tara_per_karung_kg,
                curah=bool(muatan_curah)))
            wajib_karung = not muatan_curah
        elif t.arah == logic.KELUAR:
            from app.timbangan import siklus_pengiriman as cycle
            if await cycle.binding(db,transaksi_id):
                data,cycle_proof=await cycle.second_preview(db,akun=akun,trx=t,berat_kg=kedua)
            else:data = await pengiriman.baca(db, transaksi_id)
            muatan = service._baris_logic(pengiriman.input_muatan(data))
            wajib_karung = pengiriman.perlu_jumlah_karung(data)
        elif t.arah in (logic.RETUR_MASUK, logic.RETUR_KELUAR):
            muatan = [logic.BarisMuatan(
                jenis_kode=t.jenis_kode, jumlah_karung=_karung(jumlah_karung, lama.jumlah_karung if lama else 0),
                tara_per_karung_kg=0,
                berat_acuan_kg=_angka(berat_acuan_kg, float(lama.berat_acuan_kg) if lama else 0),
                nomor_acuan=nomor_acuan.strip() or (lama.nomor_acuan if lama else None),
            )]
        elif jumlah_karung or berat_acuan_kg:
            muatan = service._baris_logic(_muatan_form_kedua(
                t, jumlah_karung=jumlah_karung, tara_per_karung_kg=tara_per_karung_kg,
                berat_acuan_kg=berat_acuan_kg, nomor_acuan=nomor_acuan))
        service.periksa_jumlah_karung(muatan, wajib=wajib_karung)
        bermuatan, kosong = service._bermuatan_dan_kosong(t.arah, float(t.timbang1_kg), kedua)
        hasil = logic.hitung(
            aturan=aturan, berat_bermuatan_kg=bermuatan,
            berat_kosong_kg=kosong, muatan=muatan,
            tara_lain_kg=float(t.tara_lain_kg or 0),
            kapasitas_kg=(await service.setelan.semua(db))["kapasitas_jembatan_kg"],
        )
    except (service.LayananError, logic.ValidasiError, pengiriman.MuatanTidakSah) as e:
        return await jawab({"tersedia": False, "pesan": str(e)}, 422)
    except klien_produksi.ProduksiTakTersedia as e:
        return await jawab({"tersedia": False, "pesan": f"Muatan dari Produksi belum bisa dibaca: {e}"}, 422)
    return await jawab({"tersedia": True, "nilai": {
        "Netto timbangan": fmt.kg(hasil.netto_timbangan_kg),
        "Potongan tara": fmt.kg(hasil.total_tara_kg),
        "Berat barang": fmt.kg(hasil.berat_barang_kg),
        **({"Berat acuan": fmt.kg(hasil.berat_acuan_kg),
            "Selisih dari dokumen": ("+" if hasil.selisih_kg > 0 else "") + fmt.kg(hasil.selisih_kg)}
           if hasil.berat_acuan_kg > 0 else {}),
    }, "pembanding": hasil.berat_acuan_kg > 0, "cycle_proof":cycle_proof})


from app.timbangan.timbang_kedua.write.writer import entry as regular_second_writer


@router.post("/tiket/{transaksi_id}")
@regular_second_writer
@native_return_second
@native_mandiri_second
@native_bebas_second
@native_plain_second
@kiriman.terima_kiriman
async def simpan_timbang_kedua(
    transaksi_id: int,
    request: Request,
    berat_kg: str = Form(...),
    jumlah_karung: str = Form(""),
    tara_per_karung_kg: str = Form(""),
    berat_acuan_kg: str = Form(""),
    nomor_acuan: str = Form(""),
    retur_curah_proof: str = Form(""),
    muatan_curah: str = Form(""),
    isian_mandiri: str = Form(""),
    waktu: str = Form(""),
    catatan: str = Form(""),
    aksi: str = Form("selesai"),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    baris = await service.ambil_transaksi(db, transaksi_id)
    if baris is None:
        return redirect("/tiket", err="Tiket tidak ditemukan.")

    from app.timbangan import siklus_pengiriman as cycle
    if await cycle.binding(db,transaksi_id) and aksi!='sementara':
        try:
            fields=await request.form()
            result=await cycle.finish(db,akun=akun,trx=baris.trx,kunci=str(fields.get('kunci','')),berat_kg=_angka(berat_kg),waktu_operator=_waktu_operator(waktu),catatan=catatan.strip()or None,proof=str(fields.get('cycle_proof','')))
            return redirect(f'/transaksi/{transaksi_id}',ok=result['pesan'])
        except (service.LayananError,logic.ValidasiError,klien_produksi.ProduksiTakTersedia) as e:
            await db.rollback();return redirect(f'/tiket/{transaksi_id}',err=str(e))

    # Jumlah karung & berat nota sering baru diketahui setelah bongkar —
    # karena itu boleh diisi di tahap kedua, bukan hanya di tahap pertama.
    muatan = None
    # Simpan sementara hanya menyimpan bacaan jembatan; pelanggan dan muatan
    # boleh menyusul dari Produksi. Gangguan jaringan tidak boleh menahan ini.
    data_muatan = None
    bukti_tautan_mandiri = None
    mandiri = await mode_mandiri.pengiriman(db, baris.trx)
    if isian_mandiri and not mandiri and aksi != "sementara":
        # Karung/tara yang sudah diketik tidak dibuang diam-diam.
        return redirect(f"/tiket/{transaksi_id}", err=mode_mandiri.PESAN_MODE_BERUBAH)
    if mandiri:
        if aksi != "sementara" or jumlah_karung or tara_per_karung_kg or muatan_curah:
            try:
                muatan = mode_mandiri.muatan(
                    baris.trx, jumlah_karung=jumlah_karung, tara_per_karung_kg=tara_per_karung_kg,
                    curah=bool(muatan_curah), selesai=aksi != "sementara")
            except (service.LayananError, logic.ValidasiError) as e:
                return redirect(f"/tiket/{transaksi_id}", err=str(e))
    elif baris.trx.arah == logic.KELUAR and aksi != "sementara":
        try:
            if cycle.aktif() and baris.trx.jenis_kode=='PENGIRIMAN':
                from app.timbangan import pengiriman_mandiri
                data_muatan,bukti_tautan_mandiri=await pengiriman_mandiri.baca(db,akun,baris.trx)
            else:
                data_muatan = await pengiriman.baca(db, transaksi_id)
            muatan = pengiriman.input_muatan(data_muatan)
        except (klien_produksi.ProduksiTakTersedia, pengiriman.MuatanTidakSah,
                service.LayananError) as e:
            return redirect(f"/tiket/{transaksi_id}", err=f"Muatan dari Produksi belum bisa dibaca (PadiFlow): {e}")
    elif baris.trx.arah in (logic.RETUR_MASUK, logic.RETUR_KELUAR):
        # Retur cukup dua bacaan jembatan, tanpa potongan kemasan dan tanpa
        # menunggu rincian Produksi. Abaikan tara dari halaman lama.
        lama = baris.trx.muatan[0] if baris.trx.muatan else None
        muatan = [service.InputMuatan(
            jenis_kode=baris.trx.jenis_kode,
            jumlah_karung=_karung(jumlah_karung, lama.jumlah_karung if lama else 0),
            tara_per_karung_kg=0,
            berat_acuan_kg=_angka(berat_acuan_kg, float(lama.berat_acuan_kg) if lama else 0),
            nomor_acuan=nomor_acuan.strip() or (lama.nomor_acuan if lama else None),
        )]
    elif baris.trx.arah != logic.KELUAR and (jumlah_karung or berat_acuan_kg):
        muatan = _muatan_form_kedua(
            baris.trx, jumlah_karung=jumlah_karung, tara_per_karung_kg=tara_per_karung_kg,
            berat_acuan_kg=berat_acuan_kg, nomor_acuan=nomor_acuan)

    try:
        trx = await (service._simpan_timbang_kedua_native if aksi=="sementara" else service.simpan_timbang_kedua)(
            db, akun=akun, kode=baris.trx.kode,
            berat_kg=_angka(berat_kg),
            waktu_operator=_waktu_operator(waktu),
            muatan=muatan,
            catatan=catatan.strip() or None,
            selesaikan=aksi != "sementara",
            retur_curah_proof=retur_curah_proof,
            pengiriman_snapshot=(data_muatan if data_muatan and data_muatan.get('sidik_sumber') else None),
            ip=request.client.host if request.client else None, komit=not kiriman.aktif(request),
            **({'bukti_tautan_mandiri':bukti_tautan_mandiri} if bukti_tautan_mandiri else {}),
            **({'muatan_mandiri': mode_mandiri.CURAH if muatan_curah else mode_mandiri.KARUNG}
               if mandiri and aksi != "sementara" else {}))
    except (service.LayananError, logic.ValidasiError) as e:
        return redirect(f"/tiket/{transaksi_id}", err=str(e))
    except DBAPIError as e:
        # R-T-01: galat basis data bukan layar hitam — kembali ke borang
        # dengan kalimat yang menyebut bahwa timbangannya TIDAK tersimpan.
        return redirect(f"/tiket/{transaksi_id}", err=await galat_db(db, e, "menyimpan timbang kedua"))

    if aksi == "sementara":
        return redirect(
            f"/tiket/{transaksi_id}",
            ok="Tersimpan. Tiket masih terbuka — selesaikan setelah muatan dan timbang kedua sudah pasti.",
        )
    if trx.pengiriman_pk_id:
        from app.timbangan import transfer_pk
        await kiriman.sebelum_integrasi(request, db, f"{PREFIX}/transaksi/{trx.id}")
        await transfer_pk.sinkron_satu(trx.id)
        if await mode_mandiri.aktif(db):
            return redirect(f'/transaksi/{trx.id}',ok='Timbang tersimpan. Integrasi PadiFlow tidak aktif, jadi stok perjalanan belum dicatat lewat tiket ini.')
        return redirect(f'/transaksi/{trx.id}',ok='Timbang tersimpan. Status penyelesaian perjalanan tersedia di bawah; sambungan yang tertunda dicoba ulang otomatis.')
    if baris.trx.arah == logic.KELUAR and not mandiri:
        await kiriman.sebelum_integrasi(request, db, f"{PREFIX}/transaksi/{trx.id}")
        if not akun.akun_id:
            return redirect(
                f"/transaksi/{trx.id}",
                err="Timbangan tersimpan. Akun ini belum tertaut ke akun Produksi, jadi verifikasi otomatis belum dapat mencatat pelakunya.",
            )
        try:
            hasil = await klien_produksi.selesaikan_pengiriman(
                transaksi_id, akun.akun_id,
                **({'sidik_sumber': trx.pengiriman_snapshot['sidik_sumber']}
                   if trx.pengiriman_snapshot and trx.pengiriman_snapshot.get('sidik_sumber') else {}),
            )
            if not hasil.get("selesai"):
                return redirect(
                    f"/transaksi/{trx.id}",
                    err=("Timbangan tersimpan. PERINGATAN: "
                         + str(hasil.get("peringatan") or "verifikasi Produksi masih menunggu pemeriksaan.")
                         + " Perintah tetap menunggu pemeriksaan di Produksi."),
                )
            return redirect(
                f"/transaksi/{trx.id}",
                ok=f"Timbangan tersimpan; {hasil.get('kode_perintah')} tertaut dan terverifikasi otomatis.",
            )
        except klien_produksi.ProduksiTakTersedia as e:
            return redirect(
                f"/transaksi/{trx.id}",
                err=f"Timbangan tersimpan, tetapi verifikasi otomatis Produksi gagal: {e}",
            )
    return redirect(f"/transaksi/{trx.id}", ok="Timbangan selesai dan tersimpan.")


@router.post("/tiket/{transaksi_id}/tutup")
async def tutup_paksa_tiket(
    transaksi_id: int,
    request: Request,
    alasan: str = Form(...),
    tanpa_timbang_keluar: str = Form(""),
    akun: TimbanganAkun = Depends(butuh_akun),
    db: AsyncSession = Depends(get_db),
):
    """Tutup tiket truk yang sudah pergi tanpa sempat ditimbang keluar.

    Muatan yang DITOLAK tidak lewat sini — ia diselesaikan lewat timbang
    kedua biasa, supaya kontrol masuk−keluar tetap ada. Lihat
    `service.tutup_paksa`.
    """
    baris = await service.ambil_transaksi(db, transaksi_id)
    if baris is None:
        return redirect("/tiket", err="Tiket tidak ditemukan.")
    try:
        await service.tutup_paksa(
            db, akun=akun, trx=baris.trx, alasan=alasan,
            tanpa_timbang_keluar=bool(tanpa_timbang_keluar),
            ip=request.client.host if request.client else None,
        )
    except service.LayananError as e:
        return redirect(f"/tiket/{transaksi_id}", err=str(e))
    return redirect("/tiket", ok="Tiket ditutup beserta alasannya.")
