"""Pemakaian tiket menurut tabel PadiFlow, disalin menjadi klaim.

**Hanya membaca tabel PadiFlow**, dan hanya berlaku selama basis datanya masih
satu. Begitu setiap alur PadiFlow mengajukan klaimnya sendiri, berkas ini
dibuang.

Klaim yang ditulis di sini bertanda `asal='pantau'`. Klaim yang diajukan
PadiFlow lewat API tidak pernah disentuh.
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

AWALAN = "pantau-"

# Setiap potongan menghasilkan: kunci, tid, pemakai, acuan, status.
# Nomor tiket ikut di kunci: satu perintah bisa berpindah tiket, dan tiket
# yang ditinggalkannya harus tetap punya riwayat sendiri.
_POTONGAN = {
    ("purchase_batches", "dibatalkan_pada"): """
        SELECT 'pantau-gabah-'||id||'-'||timbangan_transaksi_id, timbangan_transaksi_id, 'penerimaan', kode_batch,
               CASE WHEN dibatalkan_pada IS NULL THEN 'tercatat' ELSE 'dilepas' END
          FROM purchase_batches WHERE timbangan_transaksi_id IS NOT NULL""",
    ("pk_purchase_batches", "dibatalkan_pada", "status_batch"): """
        SELECT 'pantau-pk-'||id||'-'||timbangan_transaksi_id, timbangan_transaksi_id,
               CASE WHEN status_batch = 'ditolak' THEN 'penolakan' ELSE 'penerimaan' END, kode_batch,
               CASE WHEN dibatalkan_pada IS NULL THEN 'tercatat' ELSE 'dilepas' END
          FROM pk_purchase_batches WHERE timbangan_transaksi_id IS NOT NULL""",
    ("outgoing_records", "timbangan_transaksi_id", "kiriman_id", "status"): """
        SELECT 'pantau-keluar-'||id||'-'||timbangan_transaksi_id, timbangan_transaksi_id, 'pengiriman', kode,
               CASE WHEN status = 'batal' THEN 'dilepas' ELSE 'tercatat' END
          FROM outgoing_records WHERE timbangan_transaksi_id IS NOT NULL AND kiriman_id IS NULL""",
    # Kiriman bersama: beberapa perintah, satu truk, satu tiket, SATU klaim.
    ("kiriman_keluar", "timbangan_transaksi_id"): """
        SELECT 'pantau-kiriman-'||k.id||'-'||k.timbangan_transaksi_id, k.timbangan_transaksi_id, 'pengiriman',
               min(o.kode), CASE WHEN bool_or(o.status <> 'batal') THEN 'tercatat' ELSE 'dilepas' END
          FROM kiriman_keluar k JOIN outgoing_records o ON o.kiriman_id = k.id
         WHERE k.timbangan_transaksi_id IS NOT NULL GROUP BY k.id, k.timbangan_transaksi_id""",
    ("customer_returns", "timbangan_transaksi_id"): """
        SELECT 'pantau-retur-'||id||'-'||timbangan_transaksi_id, timbangan_transaksi_id, 'retur_pelanggan', kode,
               'tercatat'
          FROM customer_returns WHERE timbangan_transaksi_id IS NOT NULL""",
    ("retur_supplier", "timbangan_transaksi_id", "status"): """
        SELECT 'pantau-rs-'||id||'-'||timbangan_transaksi_id, timbangan_transaksi_id, 'retur_supplier', kode,
               CASE status WHEN 'selesai_gudang' THEN 'tercatat' WHEN 'dibatalkan' THEN 'dilepas' ELSE 'dipegang' END
          FROM retur_supplier WHERE timbangan_transaksi_id IS NOT NULL""",
    ("pengiriman_pk", "status"): """
        SELECT 'pantau-tpk-'||p.id||'-'||t.id, t.id, 'transfer_pk', 'Perjalanan PK #'||p.id,
               CASE p.status WHEN 'selesai' THEN 'tercatat' WHEN 'dibatalkan' THEN 'dilepas' ELSE 'dipegang' END
          FROM timbangan_transaksi t JOIN pengiriman_pk p ON p.id = t.pengiriman_pk_id""",
}

# Penerimaan beras dan hasil samping: satu klaim per tiket, dan TIDAK PERNAH
# dilepas di sini. Baris stoknya hilang saat barangnya habis atau masuk silo,
# padahal penerimaannya tetap terjadi.
_PRODUK = """
    SELECT 'pantau-produk-'||source_id, source_id, 'penerimaan', '{label} #'||min(id), 'tercatat'
      FROM {tabel} WHERE source_type = 'timbangan' AND source_id IS NOT NULL GROUP BY source_id"""
_STOK = {"finished_goods_stock": "stok beras", "byproduct_stock": "stok hasil samping",
         "beras_ke_silo": "pemindahan beras ke silo"}

# Bukti terakhir bagi produk yang baris stoknya sudah tiada. Menyisir seluruh
# jejak audit, jadi dijalankan jarang.
_ARSIP = """
    SELECT 'pantau-produk-'||t.id, t.id, 'penerimaan', 'arsip penerimaan produk', 'tercatat'
      FROM activity_logs a JOIN timbangan_transaksi t ON a.old_value = CAST(t.id AS text)
     WHERE a.action = 'INSERT' AND a.table_name IN ('finished_goods_stock', 'byproduct_stock')
       AND a.aksi = 'produk_timbang_masuk' AND a.field_name = 'timbangan_transaksi_id' GROUP BY t.id
    UNION
    SELECT 'pantau-produk-'||t.id, t.id, 'penerimaan', 'arsip penerimaan produk', 'tercatat'
      FROM activity_logs a JOIN timbangan_transaksi t ON split_part(a.new_value, ' · ', 1) = t.kode
     WHERE a.action = 'INSERT' AND a.table_name IN ('finished_goods_stock', 'byproduct_stock')
       AND a.new_value LIKE '% · %' GROUP BY t.id"""


async def susun(db: AsyncSession, *, arsip: bool) -> str | None:
    """CTE `pakai` dari tabel yang memang ada. `None` = tak ada PadiFlow di sini."""
    kolom: dict[str, set[str]] = {}
    for tabel, nama in (await db.execute(text(
            "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = current_schema()"))):
        kolom.setdefault(tabel, set()).add(nama)
    if "dibatalkan_pada" not in kolom.get("purchase_batches", ()):
        return None
    bagian = [sql for (tabel, *perlu), sql in _POTONGAN.items() if set(perlu) <= kolom.get(tabel, set())
              and (tabel != "kiriman_keluar" or "kiriman_id" in kolom.get("outgoing_records", ()))]
    bagian += [_PRODUK.format(tabel=t, label=label) for t, label in _STOK.items()
               if {"source_type", "source_id"} <= kolom.get(t, set())]
    if arsip and "aksi" in kolom.get("activity_logs", ()):
        bagian.append(_ARSIP)
    # Beras dan hasil samping dari satu tiket berbagi kunci; ambil satu saja.
    return ("WITH pakai AS (SELECT DISTINCT ON (kunci) * FROM ("
            + " UNION ALL ".join(f"({b})" for b in bagian)
            + ") x(kunci, tid, pemakai, acuan, status) ORDER BY kunci, acuan)")


async def salin(db: AsyncSession, pakai: str) -> None:
    """Samakan klaim `pantau` dengan pemakaian. Pemanggil yang commit."""
    # Postgres tak punya statistik atas `pakai` dan mengira isinya sedikit;
    # nested loop pilihannya mengubah kerja setengah detik menjadi setengah
    # menit pada belasan ribu tiket. Batas waktunya menjaga server tetap milik
    # pos timbang; yang gagal dicoba lagi menit berikutnya.
    await db.execute(text("SET LOCAL enable_nestloop = off"))
    await db.execute(text("SET LOCAL statement_timeout = '15s'"))
    # Melepas dulu, supaya tiket yang dicatat ulang tidak tertahan klaim lama.
    await db.execute(text(pakai + """
        UPDATE timbangan_klaim k
           SET status = 'dilepas', dilepas_pada = now(),
               alasan_lepas = CASE WHEN p.kunci IS NULL THEN 'Tidak lagi ditautkan PadiFlow'
                                   ELSE 'Dibatalkan di PadiFlow' END
          FROM timbangan_klaim s LEFT JOIN pakai p ON p.kunci = s.kunci
         WHERE k.kunci = s.kunci AND k.asal = 'pantau' AND k.status <> 'dilepas'
           AND ((p.kunci IS NULL AND k.kunci NOT LIKE 'pantau-produk-%') OR p.status = 'dilepas')"""))
    await db.execute(text(pakai + """
        UPDATE timbangan_klaim k
           SET status = p.status, acuan = p.acuan, pemakai = p.pemakai, dilepas_pada = NULL, alasan_lepas = NULL,
               tercatat_pada = CASE WHEN p.status = 'tercatat' THEN coalesce(k.tercatat_pada, now()) END
          FROM pakai p
         WHERE k.kunci = p.kunci AND k.asal = 'pantau' AND p.status <> 'dilepas'
           AND k.kunci NOT LIKE 'pantau-produk-%'
           AND (k.status, k.acuan, k.pemakai) IS DISTINCT FROM (p.status, p.acuan, p.pemakai)
           AND NOT EXISTS (SELECT 1 FROM timbangan_klaim l WHERE l.transaksi_id = k.transaksi_id
                            AND l.status <> 'dilepas' AND l.kunci <> k.kunci)"""))
    await db.execute(text(pakai + """
        INSERT INTO timbangan_klaim (kunci, transaksi_id, kode_tiket, pemakai, versi_tiket, status, acuan, asal,
                                     tercatat_pada, dilepas_pada, alasan_lepas)
        SELECT p.kunci, p.tid, t.kode, p.pemakai, v.versi, p.status, p.acuan, 'pantau',
               CASE WHEN p.status = 'tercatat' THEN now() END, CASE WHEN p.status = 'dilepas' THEN now() END,
               CASE WHEN p.status = 'dilepas' THEN 'Dibatalkan di PadiFlow' END
          FROM pakai p JOIN timbangan_transaksi t ON t.id = p.tid JOIN timbangan_versi_tiket v ON v.transaksi_id = t.id
         WHERE NOT EXISTS (SELECT 1 FROM timbangan_klaim k WHERE k.kunci = p.kunci)
         ORDER BY p.tid, p.status DESC
        ON CONFLICT DO NOTHING"""))


async def ganda(db: AsyncSession, pakai: str) -> list[tuple[int, str]]:
    """Tiket yang dipakai lebih dari satu catatan hidup: seharusnya kosong."""
    return [(b.tid, b.rincian) for b in await db.execute(text(pakai + """
        SELECT p.tid, k.acuan || ' dan ' || p.acuan AS rincian
          FROM pakai p JOIN timbangan_klaim k ON k.transaksi_id = p.tid AND k.status <> 'dilepas'
         WHERE p.status <> 'dilepas' AND k.asal = 'pantau' AND k.kunci <> p.kunci ORDER BY p.tid LIMIT 200"""))]
