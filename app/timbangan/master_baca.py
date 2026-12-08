"""Pembacaan katalog operator; layanan Simpan/koreksi tidak memakai adapter ini.

Satu jawaban Laravel memuat daftar, aturan efektif dan referensi tara. Bila
kontrak/sesi database tidak mendukung, gunakan SELURUH pembacaan kanonis.
Tidak menaruh proyeksi pada sesi ORM atau cache lintas permintaan.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import os
import time
from dataclasses import asdict, dataclass, fields

import httpx

from app.timbangan import logic, riwayat_rust as reader, service
from app.timbangan.models import TimbanganJenis

ARAH = ("MASUK", "KELUAR", "BEBAS", "TRANSFER", "RETUR_MASUK", "RETUR_KELUAR")
PATH = "/timbangan/master-penimbangan"


@dataclass(frozen=True)
class Master:
    semua: list
    aktif: list
    pilihan: dict
    jasa: list
    peta: dict
    tara: dict

    def daftar(self, *, arah=None, hanya_aktif=True):
        if arah is not None:
            return self.pilihan[arah]
        return self.aktif if hanya_aktif else self.semua

    def aturan(self, kode):
        if kode not in self.peta:
            raise service.LayananError(f"Komoditas '{kode}' tidak dikenal.")
        return self.peta[kode]


def _aturan(data):
    names = {f.name for f in fields(logic.AturanJenis)}
    if not isinstance(data, dict) or set(data) != names:
        raise ValueError("Kolom aturan berbeda")
    strings = ("kode", "nama", "arah", "acuan", "sumber_tara", "ambang_jenis", "ambang_arah")
    if any(not isinstance(data[k], str) for k in strings):
        raise ValueError("Identitas aturan berbeda")
    if any(type(data[k]) is not bool for k in ("rahasia", "cetak_bukti", "boleh_jasa")):
        raise ValueError("Penanda aturan berbeda")
    if type(data["masa_berlaku_tara_hari"]) is not int:
        raise ValueError("Masa aturan berbeda")
    for key in ("tara_tetap_kg", "tara_bawaan_kg", "ambang_nilai", "ambang_investigasi_nilai"):
        value = data[key]
        if key == "ambang_investigasi_nilai" and value is None:
            continue
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("Angka aturan berbeda")
    return logic.AturanJenis(**data)


def _decode(data):
    keys = {"contract", "semua", "aktif", "pilihan", "jasa", "aturan", "tara"}
    if not isinstance(data, dict) or set(data) != keys or type(data["contract"]) is not int or data["contract"] != 1:
        raise ValueError("Kontrak master berbeda")
    groups = []
    columns = {c.name for c in TimbanganJenis.__table__.columns}
    for name in ("semua", "aktif"):
        if not isinstance(data[name], list):
            raise ValueError("Daftar jenis berbeda")
        rows = []
        for row in data[name]:
            if not isinstance(row, dict) or set(row) != columns:
                raise ValueError("Kolom jenis berbeda")
            _aturan({k: row[k] for k in (f.name for f in fields(logic.AturanJenis))})
            if (not isinstance(row["status"], str) or type(row["urutan"]) is not int
                    or row["id"] is not None and type(row["id"]) is not int):
                raise ValueError("Identitas jenis berbeda")
            rows.append(reader._model(TimbanganJenis, row))
        if len({r.kode for r in rows}) != len(rows):
            raise ValueError("Jenis berulang")
        groups.append(rows)
    semua, aktif = groups
    all_codes = {r.kode for r in semua}
    active_codes = {r.kode: r for r in aktif}
    if not set(active_codes) <= all_codes or any(r.status != "aktif" for r in aktif):
        raise ValueError("Jenis aktif berbeda")
    if not isinstance(data["aturan"], dict) or not isinstance(data["tara"], dict) or set(data["aturan"]) != set(data["tara"]):
        raise ValueError("Peta aturan berbeda")
    peta = {kode: _aturan(row) for kode, row in data["aturan"].items()}
    if any(kode != row.kode for kode, row in peta.items()) or not all_codes <= set(peta):
        raise ValueError("Kode aturan berbeda")
    for kode, value in data["tara"].items():
        if type(value) not in (int, float) or not math.isfinite(value) or value != peta[kode].tara_default():
            raise ValueError("Referensi tara berbeda")
    if not isinstance(data["pilihan"], dict) or set(data["pilihan"]) != set(ARAH):
        raise ValueError("Arah pilihan berbeda")

    def pilih(codes):
        if (not isinstance(codes, list) or any(not isinstance(k, str) or k not in active_codes for k in codes)
                or len(set(codes)) != len(codes)):
            raise ValueError("Pilihan jenis berbeda")
        return [active_codes[k] for k in codes]

    pilihan = {arah: pilih(codes) for arah, codes in data["pilihan"].items()}
    # Validasi kontrak defensif, bukan memodifikasi keluaran yang kurang tepat.
    for arah, rows in pilihan.items():
        if [r.kode for r in rows] != [r.kode for r in aktif if r.arah in (arah, logic.BEBAS)]:
            raise ValueError("Filter arah berbeda")
    jasa = pilih(data["jasa"])
    if [r.kode for r in jasa] != [r.kode for r in aktif if r.arah == logic.MASUK and r.boleh_jasa]:
        raise ValueError("Filter jasa berbeda")
    return Master(semua, aktif, pilihan, jasa, peta, data["tara"])


async def baca(db, akun):
    if (os.environ.get("TERAFLOW_RUST_MASTER", "1") != "1" or not reader._aktif()
            or reader._KLIEN is None or reader._KUNCI is None or reader._PROSES is None
            or reader._PROSES.returncode is not None or db.get_bind().dialect.name != "postgresql"
            or db.in_transaction() or db.new or db.dirty or db.deleted):
        return None
    # Jangan membuka/memegang koneksi native selama hop pembacaan Rust.
    # Isolation tidak diketahui atau disetel berbeda: pertahankan native.
    bind = db.get_bind()
    isolation = bind.get_execution_options().get("isolation_level") or getattr(bind.dialect, "default_isolation_level", None)
    if isolation != "READ COMMITTED":
        return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims = klaim_sesi()
    if not claims:
        return None
    # Lima template fallback tetap dari definisi kanonis yang juga dipakai
    # penulis. Jangan membuat sumber aturan bisnis kedua di Rust/frontend.
    dasar = {k: asdict(logic.JENIS_PETA[k]) for k in ("BROKEN", "BROKEN_MASUK", "MENIR", "BEKATUL", "REJECT")}
    proof = {**claims, "actor": akun.id, "role": akun.role, "exp": int(time.time()) + 2,
             "path": PATH, "contract": 1, "params": {"dasar": dasar}}
    encoded = base64.urlsafe_b64encode(json.dumps(proof, separators=(",", ":"), allow_nan=False).encode()).decode().rstrip("=")
    if len(encoded) > 16384:
        return None
    sig = base64.urlsafe_b64encode(hmac.new(reader._KUNCI, encoded.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    try:
        response = await reader._KLIEN.get("/api/v1/master-penimbangan", headers={"x-riwayat-proof": encoded, "x-riwayat-signature": sig})
        if response.status_code != 200:
            return None
        return _decode(response.json())
    except (httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError, AttributeError):
        return None


def tandai(response, master):
    response.headers["X-TeraFlow-Master-Reader"] = "laravel-rust" if master is not None else "native"
    response.headers["Cache-Control"] = "no-store"
    return response
