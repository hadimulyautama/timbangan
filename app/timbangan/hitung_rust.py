"""Hitungan timbang lewat Rust, dan catatan seberapa sering Python masih dipakai.

Peralihan T2: rumusnya pindah ke `backend/src/business/services/hitung.rs`.
`logic.hitung` tetap menjadi cadangan pratinjau dan acuan pembanding sampai
seluruh penyimpan memakai Rust; berkas ini dihapus bersamanya.
"""
from __future__ import annotations

import base64
import dataclasses
import hashlib
import hmac
import json
import logging
import time

import httpx
from sqlalchemy import select, text
from sqlalchemy.orm import selectinload

from app.timbangan import logic, riwayat_rust as rr
from app.timbangan.db import sesi_db

log = logging.getLogger(__name__)
RUST, PYTHON = "laravel-rust", "native"
SEHALAMAN = 100
_ATURAN = ("arah", "acuan", "ambang_jenis", "ambang_arah")
_KOLOM = {f.name for f in dataclasses.fields(logic.Hasil)}
#: Hasil pencocokan tiket nyata sejak proses ini menyala.
_cocok = {"tiket": 0, "beda": 0, "selesai": False}
_jalur = (0.0, "")


def _angka(n) -> str | None:
    # Teks, bukan angka JSON: pembaca JSON boleh meleset satu bit terakhir.
    return None if n is None else repr(float(n))


def _kasus(*, aturan, berat_bermuatan_kg, berat_kosong_kg=None, muatan=None, tara_lain_kg=0.0, kapasitas_kg=None) -> dict:
    return {
        "aturan": {**{k: getattr(aturan, k) for k in _ATURAN}, "ambang_nilai": _angka(aturan.ambang_nilai),
                   "ambang_investigasi_nilai": _angka(aturan.ambang_investigasi_nilai)},
        "berat_bermuatan_kg": _angka(berat_bermuatan_kg), "berat_kosong_kg": _angka(berat_kosong_kg),
        "muatan": [{"jumlah_karung": b.jumlah_karung, "tara_per_karung_kg": _angka(b.tara_per_karung_kg),
                    "berat_acuan_kg": _angka(b.berat_acuan_kg)} for b in muatan or []],
        "tara_lain_kg": _angka(tara_lain_kg or 0),
        "kapasitas_kg": _angka(logic.KAPASITAS_JEMBATAN_KG if kapasitas_kg is None else kapasitas_kg),
    }


async def hitung_banyak(daftar: list[dict]) -> list | None:
    """Tiap jawaban `logic.Hasil` atau kalimat penolakan. None bila Rust tidak menjawab."""
    if rr._KLIEN is None or rr._KUNCI is None or rr._KEMAMPUAN.get("hitung_v1") is not True:
        return None
    isi = json.dumps([_kasus(**k) for k in daftar], ensure_ascii=False, separators=(",", ":"))
    tanda = base64.urlsafe_b64encode(hmac.new(rr._KUNCI, isi.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    try:
        r = await rr._KLIEN.post("/api/v1/hitung", json={"payload": isi}, headers={"x-riwayat-signature": tanda})
        jawab = r.json() if r.status_code == 200 else None
        if not isinstance(jawab, list) or len(jawab) != len(daftar):
            return None
        hasil = []
        for j in jawab:
            if "galat" in j:
                hasil.append(str(j["galat"]))
            elif set(j["hasil"]) == _KOLOM:
                hasil.append(logic.Hasil(**j["hasil"]))
            else:
                return None
        return hasil
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return None


async def hitung(**k) -> tuple[logic.Hasil, str]:
    """Seperti `logic.hitung`, ditambah siapa yang menghitung."""
    jawab = await hitung_banyak([k])
    if jawab is None:
        return logic.hitung(**k), PYTHON
    if isinstance(jawab[0], str):
        raise logic.ValidasiError(jawab[0])
    return jawab[0], RUST


def _python(k: dict):
    try:
        return logic.hitung(**k)
    except logic.ValidasiError as e:
        return str(e)


async def cocokkan_tiket() -> None:
    """Hitung ulang setiap tiket selesai di kedua bahasa. Hanya membaca.

    Contoh buatan tidak pernah sekaya data pabrik; ini yang memastikan angka
    di batas pembulatan juga sama sebelum penyimpan dialihkan.
    """
    from app.timbangan import service
    from app.timbangan.models import TIKET_SELESAI, TimbanganTransaksi as T
    _cocok.update(tiket=0, beda=0, selesai=False)
    akhir = 0
    while True:
        async with sesi_db() as db:
            tiket = (await db.scalars(select(T).where(
                T.id > akhir, T.status_tiket == TIKET_SELESAI, T.berat_bermuatan_kg.is_not(None),
            ).options(selectinload(T.muatan)).order_by(T.id).limit(SEHALAMAN))).unique().all()
            daftar = []
            for t in tiket:
                aturan = service.aturan_dari_snapshot(t) or logic.JENIS_PETA.get(t.jenis_kode) or logic.JENIS_PETA["BEBAS"]
                daftar.append(dict(
                    aturan=aturan, berat_bermuatan_kg=t.berat_bermuatan_kg, berat_kosong_kg=t.berat_kosong_kg,
                    muatan=service._baris_logic(t.muatan), tara_lain_kg=float(t.tara_lain_kg or 0), kapasitas_kg=float("inf")))
        if not tiket:
            _cocok["selesai"] = True
            return
        jawab = await hitung_banyak(daftar)
        if jawab is None:
            return
        for t, k, rust in zip(tiket, daftar, jawab):
            if _python(k) != rust:
                _cocok["beda"] += 1
                log.warning("Hitungan Rust berbeda dari Python pada tiket %s", t.id)
        _cocok["tiket"] += len(tiket)
        akhir = tiket[-1].id


async def pekerja() -> None:
    try:
        await cocokkan_tiket()
    except Exception:
        log.exception("Pencocokan hitungan berhenti")


def ringkasan_cocok() -> str:
    """Untuk `/health`."""
    siap = rr._KLIEN is not None and rr._KEMAMPUAN.get("hitung_v1") is True
    return (f"{RUST if siap else PYTHON}; tiket={_cocok['tiket']}; beda={_cocok['beda']}; "
            f"selesai={int(_cocok['selesai'])}")


_SQL_JALUR = text("""
    SELECT CASE WHEN t.jasa THEN 'JASA' ELSE t.arah END AS arah, a.aksi,
           count(*) FILTER (WHERE a.penulis = 'python') AS python, count(*) AS semua
      FROM timbangan_audit a JOIN timbangan_transaksi t ON t.kode = a.entitas_id
     WHERE a.entitas = 'transaksi' AND a.penulis IS NOT NULL AND a.waktu > now() - interval '30 days'
       AND a.aksi IN ('SIMPAN_TIMBANG_1', 'KIRIM_ULANG_TIMBANG_1', 'SIMPAN_SEMENTARA', 'SIMPAN_TIMBANG_2',
                      'TAMBAH_PENIMBANGAN', 'SELESAI_PARTAI')
     GROUP BY 1, 2 ORDER BY 1, 2""")


async def ringkasan_jalur() -> str:
    """Untuk `/health`: `arah.aksi=lewat Python/semua` selama 30 hari terakhir."""
    global _jalur
    if time.monotonic() - _jalur[0] > 300 or not _jalur[1]:
        async with sesi_db() as db:
            baris = (await db.execute(_SQL_JALUR)).all()
        _jalur = (time.monotonic(), "; ".join(f"{b.arah}.{b.aksi}={b.python}/{b.semua}" for b in baris) or "belum-ada")
    return _jalur[1]
