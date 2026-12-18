"""Satu pembaca riwayat per permintaan; sesi/hak pengguna tetap di pintu native."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import socket
import time
from contextlib import suppress
from pathlib import Path

import httpx

log = logging.getLogger(__name__)
_PROSES: asyncio.subprocess.Process | None = None
_KLIEN: httpx.AsyncClient | None = None
_KUNCI: bytes | None = None
_KEMAMPUAN: dict = {}


def _aktif() -> bool:
    return os.environ.get("TERAFLOW_RUST_RIWAYAT", "1") == "1"


def _rahasia() -> str:
    from app.timbangan.security import _kunci
    return hmac.new(_kunci(), b"teraflow:rust:riwayat:v1", hashlib.sha256).hexdigest()


async def mulai() -> None:
    global _PROSES, _KLIEN, _KUNCI, _KEMAMPUAN
    binary = Path(os.environ.get("TERAFLOW_RUST_BIN", "/app/bin/teraflow-riwayat-reader"))
    if not _aktif() or not binary.is_file() or _PROSES is not None:
        return
    from hmu_identitas.ruang_data import klaim_sesi
    try:
        claims = klaim_sesi()
        if not claims:
            return
        if "TERAFLOW_RUST_PORT" in os.environ:
            port = int(os.environ["TERAFLOW_RUST_PORT"])
        else:
            # Setiap worker native punya anak/pool terbatas sendiri. Nonce
            # kesiapan menolak proses asing bila port direbut sesudah reserve.
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                port = listener.getsockname()[1]
        secret = _rahasia()
    except (ValueError, RuntimeError):
        return
    if not 1024 <= port <= 65535:
        return
    from app.config import settings
    instance = secrets.token_hex(16)
    env = {**os.environ, "TERAFLOW_RUST_SECRET": secret, "TOKIO_WORKER_THREADS": "2",
           "HMU_COMPANY_ID": str(claims["company_id"]), "HMU_RUANG_DATA": claims["ruang_id"],
           "APP_ENV": "production", "APP_DEBUG": "false", "TERAFLOW_RUST_INSTANCE": instance,
           "DATABASE_URL": settings.database_url,"APP_TIMEZONE":settings.app_timezone,
           "APP_URL":f"http://127.0.0.1:{port}","SERVER_SHUTDOWN_TIMEOUT":"2",
           "APP_KEY":"base64:"+base64.b64encode(hashlib.sha256((secret+":app-key").encode()).digest()).decode()}
    try:
        _PROSES = await asyncio.create_subprocess_exec(
            str(binary), "serve", "--host", "127.0.0.1", "--port", str(port), env=env,
        )
        _KLIEN = httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=3,
                                  trust_env=False, limits=httpx.Limits(max_connections=4))
        _KUNCI = secret.encode()
        for _ in range(40):
            if _PROSES.returncode is not None:
                break
            try:
                response = await _KLIEN.get("/api/readiness", timeout=.2)
                if response.status_code == 200 and response.json().get("instance") == instance:
                    _KEMAMPUAN = response.json().get("capabilities", {})
                    log.info("Pembaca riwayat Laravel Rust siap; pool PostgreSQL maksimal 2")
                    return
            except (httpx.HTTPError, ValueError, AttributeError):
                pass
            await asyncio.sleep(.1)
    except (OSError, ValueError):
        log.warning("Pembaca Rust belum siap; riwayat memakai pembaca native")
    await tutup()


async def tutup() -> None:
    global _PROSES, _KLIEN, _KUNCI, _KEMAMPUAN
    proses, klien = _PROSES, _KLIEN
    _PROSES = _KLIEN = _KUNCI = None
    _KEMAMPUAN = {}
    if klien is not None:
        await klien.aclose()
    if proses is not None and proses.returncode is None:
        with suppress(ProcessLookupError):
            proses.terminate()
        try:
            await asyncio.wait_for(proses.wait(), timeout=3)
        except asyncio.TimeoutError:
            with suppress(ProcessLookupError):
                proses.kill()
            await proses.wait()




def _model(model, values):
    from datetime import date, datetime, timezone
    from sqlalchemy import Date, DateTime, Numeric
    columns = {c.name: c for c in model.__table__.columns}
    if not isinstance(values, dict) or not columns.keys() <= values.keys():
        raise ValueError("Kolom pembaca berbeda")
    converted = {}
    for name, column in columns.items():
        value = values[name]
        if value is not None:
            if isinstance(column.type, DateTime):
                value = datetime.fromisoformat(value)
                if column.type.timezone and value.tzinfo is not None:
                    value = value.astimezone(timezone.utc)
            elif isinstance(column.type, Date):
                value = date.fromisoformat(value)
            elif isinstance(column.type, Numeric) and not column.type.asdecimal:
                value = float(value)
        converted[name] = value
    return model(**converted)


def _halaman(data, requested, size):
    from types import SimpleNamespace
    from app.timbangan.models import TimbanganTransaksi, TimbanganPenimbangan
    from app.timbangan.service import BarisTransaksi
    expected = {"total", "halaman", "ukuran", "baris", "master", "pemeriksaan", "belum_ada"}
    if not isinstance(data, dict) or set(data) != expected or type(data["total"]) is not int or data["total"] < 0 or type(data["belum_ada"]) is not bool:
        raise ValueError("Kontrak pembaca berbeda")
    last = max(1, (data["total"] + size - 1) // size)
    if data["ukuran"] != size or data["halaman"] != min(requested, last) or not isinstance(data["baris"], list) or len(data["baris"]) > size:
        raise ValueError("Halaman pembaca berbeda")
    rows = []
    for row in data["baris"]:
        trx = _model(TimbanganTransaksi, row["trx"])
        trx.penimbangan = [_model(TimbanganPenimbangan, p) for p in row["penimbangan"]]
        rows.append(BarisTransaksi(trx=trx, supplier_nama=row["supplier_nama"],
                                  pengiriman_ringkasan=row["pengiriman_ringkasan"]))
    ids = [row.trx.id for row in rows]
    if len(set(ids)) != len(ids) or any(type(n) is not int or n <= 0 for n in ids) or [(b.trx.tanggal,b.trx.id) for b in rows] != sorted([(b.trx.tanggal,b.trx.id) for b in rows], reverse=True):
        raise ValueError("Urutan pembaca berbeda")
    kinds = []
    for j in data["master"]:
        if set(j) != {"kode", "nama", "status"} or not all(isinstance(v,str) for v in j.values()):
            raise ValueError("Master pembaca berbeda")
        kinds.append(SimpleNamespace(**j))
    checks = {}
    for row in data["pemeriksaan"]:
        if row["transaksi_id"] not in ids or not isinstance(row["status"], str):
            raise ValueError("Pemeriksaan pembaca berbeda")
        checks[row["transaksi_id"]] = row["status"]
    return SimpleNamespace(total=data["total"], halaman=data["halaman"], baris=rows,
                           master=kinds, pemeriksaan=checks, belum_ada=data["belum_ada"])


async def baca(db, akun, f, halaman, ukuran):
    from datetime import date
    if (not _aktif() or _KLIEN is None or _KUNCI is None or _PROSES is None or _PROSES.returncode is not None
            or db.get_bind().dialect.name != "postgresql" or db.in_transaction()
            or db.new or db.dirty or db.deleted or halaman > 2**63-1
            or not f.sertakan_void or f.supplier_id or f.petugas_id or f.nomor_polisi
            or f.dari in (date.min,date.max) or f.sampai in (date.min,date.max)):
        return None
    from hmu_identitas.ruang_data import klaim_sesi
    conn = await db.connection()
    if await conn.get_isolation_level() != "READ COMMITTED":
        return None
    params = {"dari":f.dari.isoformat(), "sampai":f.sampai.isoformat(),
              "arah":sorted(f.arah) if isinstance(f.arah,(list,tuple,set)) else [f.arah] if f.arah else [],
              "jenis":f.jenis_kode or None, "status":f.status_kontrol or None,
              "tiket":f.status_tiket or None, "cari":f.cari or None,
              "halaman":halaman, "ukuran":ukuran}
    proof = {**klaim_sesi(), "actor":akun.id, "role":akun.role, "exp":int(time.time())+2,
             "path":"/timbangan/transaksi", "contract":1, "params":params}
    encoded = base64.urlsafe_b64encode(json.dumps(proof,separators=(",",":")).encode()).decode().rstrip("=")
    sig = base64.urlsafe_b64encode(hmac.new(_KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip("=")
    try:
        response = await _KLIEN.get("/api/riwayat",headers={"x-riwayat-proof":encoded,"x-riwayat-signature":sig})
        if response.status_code != 200:
            return None
        return _halaman(response.json(),halaman,ukuran)
    except (httpx.HTTPError,ValueError,TypeError,KeyError,IndexError,OverflowError):
        return None


async def baca_acuan(db,akun):
    if (os.environ.get("TERAFLOW_RUST_ACUAN","1")!="1" or not _aktif()
            or _KLIEN is None or _KUNCI is None or _PROSES is None or _PROSES.returncode is not None
            or db.get_bind().dialect.name!="postgresql" or db.in_transaction() or db.new or db.dirty or db.deleted):
        return None
    from hmu_identitas.ruang_data import klaim_sesi
    claims=klaim_sesi()
    if not claims:return None
    conn=await db.connection()
    if await conn.get_isolation_level()!="READ COMMITTED":return None
    proof={**claims,"actor":akun.id,"role":akun.role,"exp":int(time.time())+2,"path":"/timbangan/acuan","contract":1,"params":None}
    encoded=base64.urlsafe_b64encode(json.dumps(proof,separators=(",",":")).encode()).decode().rstrip("=")
    sig=base64.urlsafe_b64encode(hmac.new(_KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip("=")
    try:
        r=await _KLIEN.get("/api/v1/acuan",headers={"x-riwayat-proof":encoded,"x-riwayat-signature":sig})
        if r.status_code!=200:return None
        rows=r.json()
        if not isinstance(rows,list) or len(rows)!=4:raise ValueError("Kontrak acuan berbeda")
        for row,title in zip(rows,("Pemasok","Pelanggan","Jenis barang","Kendaraan")):
            if (not isinstance(row,dict) or set(row)!={"judul","isi"} or row["judul"]!=title
                    or not isinstance(row["isi"],list) or not all(isinstance(n,str) for n in row["isi"])):
                raise ValueError("Kontrak acuan berbeda")
        return rows
    except (httpx.HTTPError,ValueError,TypeError,KeyError):return None
