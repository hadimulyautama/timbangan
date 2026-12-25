"""Receipt HTML Barang Masuk reguler memakai transaksi Native yang sama.

Transport ini tidak membuat antrean. UUID/form, actor, jalur dan sidik mengikuti
kiriman.py agar rollback Native dapat membaca hasil writer Rust kelak. Tanpa
UUID lama tetap pada layanan lama; setelah klaim tidak ada penulis cadangan.
"""
import json
import hmac
import os
from functools import wraps
from hashlib import sha256
from inspect import signature
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.timbangan import kiriman, logic, service
from app.timbangan.models import TimbanganKiriman
from app.timbangan.timbang_kedua.write.writer import SNAP_SQL
from app.timbangan.web import render

KINDS = frozenset(("GABAH_BASAH", "GABAH_KERING", "BERAS_PK", "BROKEN_MASUK", "BERAS_MASUK"))
FLAG = "TERAFLOW_NATIVE_PLAIN_RECEIPT"
EXTERNAL_FLAG = "TERAFLOW_NATIVE_PLAIN_EXTERNAL_RECEIPT"


def _kind(kind, *, external=False):
    if kind in KINDS:
        return True
    if not external:
        return False
    from app.timbangan.barang_masuk.write.first import external_kind
    return external_kind(kind)


def external_status():
    return "native-ready" if all(os.getenv(f, "1") == "1" for f in (FLAG, EXTERNAL_FLAG)) else "replay-only"


def status():
    return "native-ready" if os.getenv(FLAG, "1") == "1" else "replay-only"


def _uuid(value):
    try:
        return str(UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def _answer(data):
    # Tujuan berasal dari receipt milik route internal, bukan return URL klien.
    response = redirect_location(data["tujuan"])
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-TeraFlow-Native-Plain-Receipt"] = "v1"
    return response


def redirect_location(location):
    from fastapi.responses import RedirectResponse
    return RedirectResponse(location, status_code=303)


def _hold(request, fields, *, message=None, status_code=503, ident=None, retry=True):
    response = render(
        request, "kiriman_belum_dikonfirmasi.html", fields=fields, ident=ident,
        action=request.url.path,
        status_href=f"/timbangan/transaksi/{ident}" if ident else "/timbangan/tiket",
        pesan=message, boleh_coba=retry,
    )
    response.status_code = status_code
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-TeraFlow-Native-Plain-Receipt"] = "v1"
    return response


async def _existing(db, key, actor, path, fingerprint, *, own_reservation=False):
    item = await db.get(TimbanganKiriman, key)
    if item is None:
        return None, None
    if item.akun_id != actor.id:
        return item, (403, "Kunci ini milik akun lain.")
    if item.jalur != path or item.sidik != fingerprint:
        return item, (409, "Isi berubah untuk kunci yang sudah dipakai. Periksa hasil sebelumnya; jangan buat kiriman pengganti.")
    if not item.jawaban and not own_reservation:
        return item, (503, "Kiriman belum dikonfirmasi. Periksa dengan kunci yang sama.")
    return item, None


async def _reserve(db, key, actor, path, fingerprint):
    # PK menunggu pemegang key yang lain. Receipt dan mutasi tiket commit sekali.
    from sqlalchemy.dialects.postgresql import insert
    inserted = await db.scalar(insert(TimbanganKiriman).values(
        kunci=key, akun_id=actor.id, jalur=path, sidik=fingerprint,
    ).on_conflict_do_nothing(index_elements=["kunci"]).returning(TimbanganKiriman.kunci))
    # Query terdahulu mungkin membaca receipt sebelum transaksi lain commit.
    return await _existing(db, key, actor, path, fingerprint, own_reservation=inserted is not None)


async def _linked(db, ident):
    from app.timbangan.klaim.persistence import dao
    k = await dao.klaim_hidup(db, ident)
    # Tiket keluar memang dipegang pengiriman sejak dipilih; yang dilarang di
    # sini hanya penerimaan dan retur, sama dengan daftar tabel di bawah.
    if k is not None and k.pemakai not in ("pengiriman", "transfer_pk"):
        return True
    # Tabel lintas aplikasi opsional. Tidak menulis/menambah kunci pada tabel itu.
    pointers = (
        ("purchase_batches", "timbangan_transaksi_id"),
        ("pk_purchase_batches", "timbangan_transaksi_id"),
        ("retur_supplier", "timbangan_transaksi_id"),
        ("retur_supplier", "penerimaan_tiket_id"),
        ("customer_returns", "timbangan_transaksi_id"),
        ("retur_rincian", "timbangan_transaksi_id"),
        ("timbangan_siklus_pengiriman", "transaksi_id"),
    )
    for table, column in pointers:
        if await db.scalar(text("SELECT to_regclass(:name) IS NOT NULL"), {"name": table}):
            if await db.scalar(text(f"SELECT EXISTS(SELECT 1 FROM {table} WHERE {column}=:id)"), {"id": ident}):
                return True
    return False


async def _snapshot(db, ident, *, lock=False):
    if lock:
        await db.execute(text("SELECT id FROM timbangan_transaksi WHERE id=:id FOR UPDATE"), {"id": ident})
    raw = await db.scalar(text(SNAP_SQL), {"id": ident})
    return json.loads(raw) if raw else None


def _regular(snapshot, *, external=False):
    if not snapshot:
        return False
    t = snapshot["ticket"]
    return (
        t["arah"] == logic.MASUK and _kind(t["jenis_kode"], external=external)
        and t["cara_timbang"] == "DUA_KALI" and not t["jasa"]
        and t["pelanggan_id"] is None and (t["supplier_id"] or 0) > 0
        and all(t.get(k) is None for k in (
            "jasa_id", "pengiriman_pk_id", "pengiriman_snapshot", "lintasan_transfer",
            "purchase_batch_id", "pk_purchase_batch_id",
        ))
        and bool(t["aturan_snapshot"])
    )

def _free(snapshot):
    if not snapshot:
        return False
    t=snapshot["ticket"]
    try:
        rule=json.loads(t["aturan_snapshot"])
    except (ValueError,TypeError):
        return False
    return (
        t["arah"]==logic.BEBAS and t["jenis_kode"]=="BEBAS"
        and t["cara_timbang"] in ("SEKALI","DUA_KALI") and not t["jasa"]
        and t["supplier_id"] is None and (t["pelanggan_id"] or 0)>0
        and all(t.get(k) is None for k in ("jasa_id","pengiriman_pk_id","pengiriman_snapshot",
            "lintasan_transfer","purchase_batch_id","pk_purchase_batch_id","pihak_nama"))
        and isinstance(rule,dict) and rule.get("kode")=="BEBAS" and rule.get("arah")==logic.BEBAS
        and rule.get("sumber_tara")==logic.TARA_MANUAL and rule.get("acuan")==logic.ACUAN_TIDAK_ADA
        and rule.get("ambang_jenis")==logic.AMBANG_TIDAK_ADA
    )


async def _commit(db):
    await db.commit()


def _digest(snapshot):
    return sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def form_proof(snapshot, actor, key, ident):
    """Versi snapshot untuk aksi baru, bukan bukti sukses kiriman lama."""
    from app.timbangan.mandiri_plain import family_of
    from app.timbangan.retur_masuk.write.plain import family_of as return_family
    if not (_regular(snapshot, external=True) or _free(snapshot) or family_of(snapshot) or return_family(snapshot)):
        return None
    from app.timbangan.security import _kunci
    from hmu_identitas.ruang_data import klaim_sesi
    version = _digest(snapshot)
    raw = json.dumps([1, klaim_sesi(), actor.id, actor.role,
                      f"/timbangan/tiket/{ident}", key, version], sort_keys=True, separators=(",", ":"))
    seal = hmac.new(_kunci(), raw.encode(), sha256).hexdigest()
    return "v1." + version + "." + seal


def _family_policy(family):
    if family in ("return_incoming","return_outgoing"):
        from app.timbangan.retur_masuk.write import plain
    else:
        from app.timbangan import mandiri_plain as plain
    return plain

def _entry(stage, *, bebas=False, family=None):
    def decorate(function):
        @wraps(function)
        async def wrapped(*args, **kw):
            request, db, actor = kw["request"], kw["db"], kw["akun"]
            if getattr(request.state,"native_plain_receipt_owned",False):
                return await function(*args,**kw)
            if request.headers.get(kiriman.HEADER) or db.bind.dialect.name != "postgresql":
                return await function(*args, **kw)
            form = await request.form()
            key = str(form.get("kunci", ""))
            if not _uuid(key):
                return await function(*args, **kw)  # kompatibilitas klien tanpa UUID
            if stage == "first":
                kind = str(kw["jenis_kode"])
                if family is not None:
                    first_scope = _family_policy(family).first_scope
                    if not first_scope(kw,form,family):
                        return await function(*args,**kw)
                else:
                    if (
                        not (kind=="BEBAS" if bebas else _kind(kind, external=True)) or request.url.path != f"/timbangan/timbang/{kind}"
                        or form.get("cara_timbang", "DUA_KALI") not in (("SEKALI","DUA_KALI") if bebas else ("DUA_KALI",))
                        or not str(form.get("supplier_id", "")).isdigit()
                        or int(form["supplier_id"]) <= 0
                        or any(str(form.get(k, "")).strip() for k in (
                            "kode", "pihak_nama", "jasa", "jasa_id", "pelanggan_id",
                            "transfer_asal", "transfer_tujuan", "lintasan_format",
                            "pengiriman_pk_id", "siklus_pengiriman_id", "segel_siklus",
                        ))
                    ):
                        return await function(*args, **kw)
                ident = None
            else:
                ident = kw["transaksi_id"]
                if form.get("aksi", "selesai") not in ("sementara", "selesai"):
                    return await function(*args, **kw)
            if db.in_transaction() or db.new or db.dirty or db.deleted:
                # Jangan mengesahkan pekerjaan milik pemanggil lain.
                return _hold(request, list(form.multi_items()), ident=ident)

            fields = list(form.multi_items())
            fingerprint = sha256(json.dumps([sorted(fields, key=lambda p: p[0]), ""], ensure_ascii=False).encode()).hexdigest()
            saved_state = getattr(request.state, "kiriman", None)
            saved_owner = getattr(request.state,"native_plain_receipt_owned",False)
            try:
                snapshot = None
                if stage == "second":
                    snapshot = await _snapshot(db, ident)
                    ticket_scope = _family_policy(family).ticket_scope
                    scoped=ticket_scope(snapshot,family) if family is not None else (_free(snapshot) and snapshot["ticket"]["cara_timbang"]=="DUA_KALI" if bebas else _regular(snapshot, external=True))
                    if not scoped:
                        await db.rollback()
                        return await function(*args, **kw)
                item, error = await _existing(db, key, actor, request.url.path, fingerprint)
                if error:
                    await db.rollback()
                    return _hold(request, fields, message=error[1], status_code=error[0], ident=ident, retry=error[0] == 503)
                if item is not None:
                    answer = json.loads(item.jawaban)
                    await db.rollback()
                    return _answer(answer)
                if stage == "first" and family is not None:
                    rule_supported = _family_policy(family).rule_supported
                    if not await rule_supported(db,str(kw["jenis_kode"]),family):
                        await db.rollback()
                        return await function(*args,**kw)
                if stage == "first" and bebas:
                    rule=await service.aturan_untuk(db,"BEBAS")
                    if (rule.arah!=logic.BEBAS or rule.sumber_tara!=logic.TARA_MANUAL
                        or rule.acuan!=logic.ACUAN_TIDAK_ADA or rule.ambang_jenis!=logic.AMBANG_TIDAK_ADA):
                        await db.rollback()
                        return await function(*args,**kw)
                if stage == "first":
                    original_actor = await db.scalar(text("SELECT dibuat_oleh_id FROM timbangan_transaksi WHERE kunci_kiriman=:key"), {"key": key})
                    if original_actor is not None and original_actor != actor.id:
                        await db.rollback()
                        return _hold(request, fields, status_code=403, retry=False, message="Kunci tiket ini milik akun lain.")
                if stage == "second" and await _linked(db, ident):
                    await db.rollback()
                    return await function(*args, **kw)
                if stage == "second" and (family is not None or bebas or form.get("aksi", "selesai") == "sementara"):
                    supplied = str(form.get("native_receipt_proof", ""))
                    if supplied:
                        expected = form_proof(snapshot, actor, key, ident)
                        if not expected or not hmac.compare_digest(supplied, expected):
                            await db.rollback()
                            return _hold(request, fields, ident=ident, status_code=409, retry=False, message="Versi formulir/tiket berubah. Periksa tiket sebelum membuat aksi baru.")
                    elif snapshot["ticket"]["timbang2_kg"] is not None:
                        # #95 tidak mencatat key aksi sementara. Tidak ada cara
                        # membedakan ACK lama hilang dari aksi baru melalui angka.
                        await db.rollback()
                        return _hold(request, fields, ident=ident, retry=False, message="Formulir lama belum memiliki versi receipt yang dapat dibuktikan. Angka kedua sudah tercatat; periksa hasil tiket. Jangan buat kiriman pengganti untuk konfirmasi yang belum pasti.")
                external = not bebas and (str(kw["jenis_kode"]) if stage == "first" else snapshot["ticket"]["jenis_kode"]) not in KINDS
                flags = (_family_policy(family).NATIVE_FLAG,) if family is not None else ("TERAFLOW_NATIVE_PLAIN_BEBAS_RECEIPT",) if bebas else (FLAG, EXTERNAL_FLAG) if external else (FLAG,)
                if any(os.getenv(flag,"1")!="1" for flag in flags):
                    await db.rollback()
                    return _hold(request, fields, ident=ident, message="Penyimpanan intent baru sedang ditahan. Hasil yang sudah tersimpan tetap dapat diperiksa dengan kunci yang sama.")
                item, error = await _reserve(db, key, actor, request.url.path, fingerprint)
                if error:
                    await db.rollback()
                    return _hold(request, fields, message=error[1], status_code=error[0], ident=ident, retry=error[0] == 503)
                if item.jawaban:
                    answer = json.loads(item.jawaban)
                    await db.rollback()
                    return _answer(answer)
                if stage == "second":
                    current = await _snapshot(db, ident, lock=True)
                    if current != snapshot or await _linked(db, ident):
                        await db.rollback()
                        return _hold(request, fields, ident=ident, status_code=409, retry=False, message="Tiket berubah sejak pemeriksaan Simpan. Periksa hasil tiket sebelum mengirim ulang.")
                from app.timbangan.security import butuh_akun
                fresh = await butuh_akun(request)
                if fresh.id != actor.id or fresh.role != actor.role:
                    await db.rollback()
                    return _hold(request, fields, ident=ident, status_code=403, retry=False, message="Sesi/hak akses berubah. Periksa sesi sebelum mengirim.")
                # Handler/layanan Native yang sama menulis dengan komit=False.
                request.state.kiriman = item
                request.state.native_plain_receipt_owned = True
                response = await function(*args, **kw)
                result = kiriman._hasil(response, key)
                if not result["tersimpan"]:
                    await db.rollback()
                    return response
                if stage == "first":
                    path = urlsplit(result["tujuan"]).path
                    candidate = path.rsplit("/", 1)[-1]
                    ident = int(candidate) if candidate.isdigit() else None
                    original_actor = await db.scalar(text("SELECT dibuat_oleh_id FROM timbangan_transaksi WHERE id=:id"), {"id": ident})
                    if original_actor != actor.id:
                        await db.rollback()
                        return _hold(request, fields, ident=ident, status_code=403, retry=False, message="Kunci tiket ini milik akun lain.")
                item.jawaban = json.dumps(result, ensure_ascii=False)
                await _commit(db)
                response.headers["Cache-Control"] = "no-store"
                response.headers["X-TeraFlow-Native-Plain-Receipt"] = "v1"
                return response
            except DBAPIError:
                # COMMIT mungkin sudah terjadi. Tidak memanggil writer lain.
                await db.rollback()
                return _hold(request, fields, ident=ident)
            except Exception:
                await db.rollback()
                raise
            finally:
                request.state.kiriman = saved_state
                request.state.native_plain_receipt_owned = saved_owner
        wrapped.__signature__ = signature(function, eval_str=True)
        return wrapped
    return decorate


first = _entry("first")
second = _entry("second")
bebas_first = _entry("first", bebas=True)
bebas_second = _entry("second", bebas=True)
jasa_first = _entry("first", family="jasa")
transfer_first = _entry("first", family="transfer")
# Route identifies the second-stage family from its canonical snapshot.
def mandiri_second(function):
    return _entry("second",family="jasa")(_entry("second",family="transfer")(function))


return_incoming_first = _entry("first",family="return_incoming")
return_outgoing_first = _entry("first",family="return_outgoing")
def return_second(function):
    return _entry("second",family="return_incoming")(_entry("second",family="return_outgoing")(function))
