"""SQL versi, perubahan, dan klaim tiket. Tidak memutuskan boleh atau tidaknya."""
from __future__ import annotations

import json

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .models import DILEPAS, PADIFLOW, PANTAU, PEMAKAIAN_LENGKAP, KlaimTiket, Sambungan

_ISI = """
  jsonb_build_object(
    'tiket', to_jsonb(t),
    'muatan', coalesce((SELECT jsonb_agg(to_jsonb(m) ORDER BY m.urutan, m.id)
                          FROM timbangan_muatan m WHERE m.transaksi_id = t.id), '[]'::jsonb),
    'penimbangan', coalesce((SELECT jsonb_agg(to_jsonb(p) ORDER BY p.urutan, p.id)
                               FROM timbangan_penimbangan p WHERE p.transaksi_id = t.id), '[]'::jsonb))::text
"""

_SATU = text(f"""
    SELECT v.transaksi_id, v.versi, v.dihapus, CASE WHEN t.id IS NOT NULL THEN {_ISI} END AS isi
      FROM timbangan_versi_tiket v LEFT JOIN timbangan_transaksi t ON t.id = v.transaksi_id
     WHERE v.transaksi_id = :tid
""")

# ── Urut menurut nomor TRANSAKSI, bukan nomor urut biasa ──
#
# Nomor urut diambil saat menulis, bukan saat commit. Pembaca yang sudah
# sampai ke nomor 11 akan melewatkan nomor 10 yang baru commit sesudahnya, dan
# tiketnya tak pernah tersalin. Dengan membaca hanya transaksi yang lebih tua
# daripada transaksi tertua yang masih berjalan, apa pun yang commit nanti
# pasti bernomor lebih besar daripada penanda pembaca.
_PERUBAHAN = text(f"""
    SELECT v.transaksi_id, v.versi, v.dihapus, v.xid,
           CASE WHEN t.id IS NOT NULL THEN {_ISI} END AS isi
      FROM timbangan_versi_tiket v LEFT JOIN timbangan_transaksi t ON t.id = v.transaksi_id
     WHERE (v.xid, v.transaksi_id) > (:xid, :tid)
       AND v.xid < txid_snapshot_xmin(txid_current_snapshot())
     ORDER BY v.xid, v.transaksi_id
     LIMIT :batas
""")


def _urai(baris) -> dict:
    # Bobot dikirim sebagai teks desimal apa adanya; pecahan biner di tengah
    # jalan bisa membuat jumlahnya meleset dari yang tersimpan.
    isi = json.loads(baris.isi, parse_float=str) if baris.isi else {"tiket": None, "muatan": [], "penimbangan": []}
    return {"tiket_id": baris.transaksi_id, "versi": baris.versi, "dihapus": baris.dihapus, **isi}


async def baca_tiket(db: AsyncSession, tid: int) -> dict | None:
    baris = (await db.execute(_SATU, {"tid": tid})).first()
    return _urai(baris) if baris else None


async def batas_transaksi(db: AsyncSession) -> int:
    return await db.scalar(text("SELECT txid_snapshot_xmax(txid_current_snapshot())"))


async def perubahan(db: AsyncSession, *, xid: int, tid: int, batas: int) -> list[tuple[int, dict]]:
    baris = (await db.execute(_PERUBAHAN, {"xid": xid, "tid": tid, "batas": batas})).all()
    return [(b.xid, _urai(b)) for b in baris]


async def kunci_tiket(db: AsyncSession, tid: int):
    """Kunci yang sama dengan yang diambil layar koreksi, pembatalan, dan Rust."""
    await db.execute(text("SET LOCAL lock_timeout = '3s'"))
    return (await db.execute(text("""
        SELECT id, kode, status_tiket, status_transaksi FROM timbangan_transaksi WHERE id = :tid FOR UPDATE
    """), {"tid": tid})).mappings().first()


async def klaim(db: AsyncSession, kunci: str, *, kunci_baris: bool = False) -> KlaimTiket | None:
    q = select(KlaimTiket).where(KlaimTiket.kunci == kunci).execution_options(populate_existing=True)
    return await db.scalar(q.with_for_update() if kunci_baris else q)


async def klaim_hidup(db: AsyncSession, tid: int) -> KlaimTiket | None:
    return await db.scalar(select(KlaimTiket).where(KlaimTiket.transaksi_id == tid, KlaimTiket.status != DILEPAS))


async def semua_klaim(db: AsyncSession, tid: int) -> list[KlaimTiket]:
    return list((await db.scalars(select(KlaimTiket).where(KlaimTiket.transaksi_id == tid)
                                  .order_by(KlaimTiket.dibuat).execution_options(populate_existing=True))).all())


async def hidup_padiflow(db: AsyncSession, *, sesudah: str = "", batas: int | None = None):
    """Jumlahnya, atau satu halaman kuncinya bila `batas` diisi."""
    syarat = (KlaimTiket.asal == PADIFLOW, KlaimTiket.status != DILEPAS)
    if batas is None:
        return await db.scalar(select(func.count()).select_from(KlaimTiket).where(*syarat))
    return (await db.execute(select(KlaimTiket.kunci, KlaimTiket.transaksi_id, KlaimTiket.pemakai).where(*syarat, KlaimTiket.kunci > sesudah)
                             .order_by(KlaimTiket.kunci).limit(batas))).all()


async def lengkap(db: AsyncSession) -> bool:
    return await db.get(Sambungan, PEMAKAIAN_LENGKAP) is not None


async def tandai_lengkap(db: AsyncSession) -> None:
    if not await lengkap(db):
        db.add(Sambungan(nama=PEMAKAIAN_LENGKAP))
        # Salinan pemantau sudah digantikan laporan PadiFlow sendiri.
        await db.execute(delete(KlaimTiket).where(KlaimTiket.asal == PANTAU))


async def identitas_basis(db: AsyncSession) -> str | None:
    """Sidik basis data ini. Dua aplikasi yang jawabannya berbeda memang terpisah."""
    if db.get_bind().dialect.name != "postgresql":
        return None
    return await db.scalar(text("""
        SELECT left(encode(sha256(convert_to(system_identifier::text || '/' ||
               (SELECT oid FROM pg_database WHERE datname = current_database()), 'UTF8')), 'hex'), 12)
          FROM pg_control_system()"""))


async def pelanggan_ada(db: AsyncSession, pid: int) -> bool:
    return bool(await db.scalar(text("SELECT EXISTS(SELECT 1 FROM pelanggan WHERE id = :id)"), {"id": pid}))


async def akun_pengguna(db: AsyncSession, uid: int | None) -> int | None:
    """Akun timbang milik pengguna PadiFlow, bila ia punya."""
    return await db.scalar(text("SELECT id FROM timbangan_akun WHERE user_id = :uid ORDER BY id LIMIT 1"),
                           {"uid": uid}) if uid else None
