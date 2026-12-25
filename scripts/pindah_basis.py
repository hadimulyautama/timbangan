#!/usr/bin/env python3
"""Pindahkan TeraFlow ke basis datanya sendiri, sekali saja, saat menyala.

Dijalankan `docker/entrypoint.sh` sebelum server bila `TERAFLOW_DATABASE_URL`
disetel. Urutannya:

  1. basis data baru sudah berisi TeraFlow  → selesai, langsung dipakai.
  2. basis data baru kosong → semua penulisan ke tabel TeraFlow di basis data
     lama ditahan, isinya disalin, jumlah dan isinya dicocokkan, lalu tabel
     lamanya dipagari sehingga hanya bisa diisi penyalin PadiFlow.

Gagal di langkah mana pun berarti keluar dengan galat SEBELUM pagar dipasang:
Railway mempertahankan server lama, dan basis data lama tidak berubah. Basis
data baru yang tersalin separuh ditandai, dan dikosongkan pada percobaan
berikutnya.

Mundur (`TERAFLOW_KEMBALI=ya`) hanya selama belum ada tiket yang berubah di
basis data baru; sesudah itu basis data lama sudah tertinggal.
"""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys

import asyncpg

from app.config import _url_asyncpg
from app.timbangan.salinan import inti
from app.timbangan.salinan.aturan import AWALAN, KIRIM, PAGAR, PAGAR_LAMA, SUMBER, TERIMA

BELUM = "teraflow: penyalinan belum selesai"
PINDAH, SEJAK = "pindah_basis", "pindah_sejak"
#: Catatan pemakaian juga ditulis PadiFlow. Menahannya berarti menahan
#: PadiFlow, dan selisih beberapa baris statistik tidak merugikan siapa pun.
STATISTIK = ("hmu_usage_events", "hmu_monitoring_sources")


def kata(pesan: str) -> None:
    print(f"[pindah] {pesan}", flush=True)


class Gagal(Exception):
    pass


def _url(nama: str) -> str:
    # Bentuk yang dimengerti asyncpg dan pg_dump sekaligus.
    return _url_asyncpg(os.environ.get(nama, "")).replace("postgresql+asyncpg://", "postgresql://", 1)


async def _sambung(url: str):
    c = await asyncpg.connect(url)
    # Isi baris dibandingkan sebagai teks, jadi kedua sisi harus menulisnya sama.
    await c.execute("SET timezone = 'UTC'; SET datestyle = 'ISO, YMD'; SET extra_float_digits = 1; SET bytea_output = 'hex'")
    return c


async def _ada(c, tabel: str) -> bool:
    return await c.fetchval("SELECT to_regclass($1) IS NOT NULL", tabel)


async def _tabel(c) -> list[str]:
    return [r[0] for r in await c.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")]


async def _sidik(c, tabel: str, syarat: str = "true") -> tuple[int, str]:
    r = await c.fetchrow(f"""SELECT count(*), coalesce(md5(string_agg(h, '' ORDER BY h COLLATE "C")), '') FROM
                             (SELECT md5(r::text) AS h FROM {tabel} r WHERE {syarat}) x""")
    return r[0], r[1]


async def _tanda(c) -> str | None:
    if not await _ada(c, "timbangan_sambungan"):
        return None
    return await c.fetchval("SELECT nilai FROM timbangan_sambungan WHERE nama = $1", PINDAH)


def _milik_teraflow(tabel: str) -> bool:
    return tabel.startswith("timbangan_") or tabel == "alembic_version_timbangan"


async def _periksa_padiflow() -> None:
    from app.timbangan import klien_produksi
    try:
        jawab = await klien_produksi._minta("GET", "/internal/salinan/ringkasan")
    except klien_produksi.ProduksiTakTersedia as e:
        raise Gagal(f"PadiFlow belum siap menerima dan mengirim salinan: {e}") from e
    if jawab.get("kontrak") != inti.KONTRAK:
        raise Gagal("Versi salinan PadiFlow berbeda")


async def salin(lama_url: str, baru_url: str) -> None:
    lama, baru = await _sambung(lama_url), await _sambung(baru_url)
    try:
        if await baru.fetchval(inti.SQL_BASIS) == await lama.fetchval(inti.SQL_BASIS):
            raise Gagal("TERAFLOW_DATABASE_URL menunjuk basis data yang sama dengan PadiFlow")
        if not await lama.fetchval("SELECT 1 FROM timbangan_sambungan WHERE nama = 'pemakaian_lengkap'"):
            raise Gagal("Penjaga tiket belum beralih ke klaim API (KLAIM_MASUK=api di PadiFlow belum tuntas)")
        await _periksa_padiflow()

        # Sisa percobaan yang terhenti tepat sesudah pagarnya terpasang.
        await _cabut_pagar(lama)
        semua = await _tabel(lama)
        milik = [t for t in semua if _milik_teraflow(t)]
        salinan = [t for t in semua if (t in TERIMA or t in KIRIM or t == "arus_proses_terpadu") and t not in milik]
        kosong = {"arus_proses_terpadu"}
        buang = [t for t in semua if t not in milik and t not in salinan]

        kunci = lama.transaction()
        await kunci.start()
        await lama.execute("SET LOCAL lock_timeout = '30s'")
        kata("menahan penulisan tiket di basis data lama")
        await lama.execute(f"LOCK TABLE {', '.join(t for t in semua if t in milik or (t in KIRIM and t not in STATISTIK))} IN SHARE MODE")

        await baru.execute(f"COMMENT ON SCHEMA public IS '{BELUM}'")
        kata(f"menyalin {len(milik)} tabel TeraFlow dan {len(salinan)} salinan PadiFlow")
        dump = subprocess.Popen(
            ["pg_dump", "--no-owner", "--no-privileges", "--no-comments", "--format=custom", "--schema=public",
             *(f"--exclude-table-data=public.{t}" for t in [*buang, *kosong]), lama_url], stdout=subprocess.PIPE)
        pulih = subprocess.run(["pg_restore", "--no-owner", "--no-privileges", "--clean", "--if-exists",
                                "--dbname", baru_url], stdin=dump.stdout, capture_output=True, text=True)
        dump.stdout.close()
        if dump.wait() != 0:
            raise Gagal("pg_dump gagal")
        if pulih.returncode != 0:
            # Tidak langsung menyerah: yang menentukan pencocokan di bawah.
            kata("pg_restore memberi peringatan: " + pulih.stderr.strip()[-800:])

        await baru.execute(f"COMMENT ON SCHEMA public IS '{BELUM}'")
        await _rapikan(baru, await lama.fetchval(inti.SQL_BASIS), salinan, buang)
        await _cocokkan(lama, baru, milik, salinan)
        await _coba_tulis(baru, [t for t in semua if t in milik or t in KIRIM])

        # Urutan ini penting: basis data baru dinyatakan sah dulu, baru yang
        # lama dipagari. Terhenti di antaranya aman, karena tanpa pagar di
        # yang lama percobaan berikutnya menyalin ulang.
        for sql in (inti.sql_pagar(AWALAN, "TeraFlow", "public"),
                    *(inti.sql_pasang_pagar(AWALAN, t) for t in PAGAR_LAMA if t in semua)):
            await lama.execute(sql)
        tujuan = await baru.fetchval(inti.SQL_BASIS)
        await baru.execute("INSERT INTO timbangan_sambungan (nama, nilai) VALUES ($1, txid_current()::text) "
                           "ON CONFLICT (nama) DO UPDATE SET nilai = excluded.nilai", SEJAK)
        await lama.execute("INSERT INTO timbangan_sambungan (nama, nilai) VALUES ($1, $2) "
                           "ON CONFLICT (nama) DO UPDATE SET nilai = excluded.nilai, waktu = now()", PINDAH, tujuan)
        await kunci.commit()
        await baru.execute("COMMENT ON SCHEMA public IS 'teraflow'")
        kata(f"selesai; basis data TeraFlow sekarang {tujuan}")
    finally:
        await lama.close()
        await baru.close()


async def _rapikan(c, asal: str, salinan: list[str], buang: list[str]) -> None:
    async with c.transaction():
        await c.execute("SET LOCAL client_min_messages = warning")
        for t in buang:
            await c.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
        # Salinan ditulis penyalin, bukan aplikasi: ikatan dan pemicu buatan
        # PadiFlow tidak berlaku di sini.
        for r in await c.fetch("SELECT conrelid::regclass::text t, conname FROM pg_constraint c "
                               "WHERE contype = 'f' AND conrelid::regclass::text = ANY($1)", salinan):
            await c.execute(f'ALTER TABLE {r["t"]} DROP CONSTRAINT "{r["conname"]}"')
        for r in await c.fetch("SELECT tgrelid::regclass::text t, tgname FROM pg_trigger "
                               "WHERE NOT tgisinternal AND tgrelid::regclass::text = ANY($1)", salinan):
            if not (r["tgname"] == f"{AWALAN}salinan_catat" and r["t"] in KIRIM):
                await c.execute(f'DROP TRIGGER "{r["tgname"]}" ON {r["t"]}')
        # Pencatat perubahan PadiFlow juga terpasang di tabel yang dipakai
        # berdua; tabel catatannya sendiri tidak ikut pindah.
        await c.execute("DROP FUNCTION IF EXISTS salinan_catat() CASCADE")
        # Catatan milik PadiFlow yang tidak ada urusannya dengan pos timbang.
        await c.execute("SET LOCAL session_replication_role = replica")
        for t in KIRIM.values():
            if t.hanya and t.nama in salinan:
                await c.execute(f"DELETE FROM {t.nama} WHERE NOT ("
                                + " AND ".join(f"{k} = '{v}'" for k, v in t.hanya.items()) + ")")
        await c.execute("DELETE FROM setelan_pabrik WHERE kunci <> 'ruang_data_perusahaan'")
        await c.execute("UPDATE outgoing_items SET harga_per_kg = NULL, total_harga = NULL")
        await c.execute("SET LOCAL session_replication_role = origin")
        # Nomor transaksi basis data lama tidak berlaku di sini.
        await c.execute(f"UPDATE {AWALAN}salinan_perubahan SET xid = txid_current()")
        await c.execute("UPDATE timbangan_versi_tiket SET xid = txid_current()")
        # Ditandai terpisah sejak detik pertama: petugas bisa masuk sebelum
        # putaran penyalin yang pertama selesai.
        await c.execute(f"DELETE FROM {AWALAN}salinan_sumber")
        await c.execute(f"INSERT INTO {AWALAN}salinan_sumber (nama, basis, terpisah) VALUES ($1, $2, true)", SUMBER, asal)
        await c.execute(inti.sql_pagar(AWALAN, "PadiFlow", "public"))
        for t in PAGAR:
            if t in salinan:
                await c.execute(inti.sql_pasang_pagar(AWALAN, t))
    await c.execute("ANALYZE")


async def _coba_tulis(c, milik: list[str]) -> None:
    """Tulis ulang satu baris di setiap tabel, lalu batalkan: pemicunya harus jalan di sini."""
    for t in milik:
        kolom = await c.fetchval("SELECT attname FROM pg_attribute WHERE attrelid = to_regclass($1) AND attnum > 0 "
                                 "AND NOT attisdropped AND attgenerated = '' ORDER BY attnum LIMIT 1", t)
        coba = c.transaction()
        await coba.start()
        try:
            await c.execute(f'UPDATE {t} SET "{kolom}" = "{kolom}" WHERE ctid = (SELECT ctid FROM {t} LIMIT 1)')
        except asyncpg.PostgresError as e:
            raise Gagal(f"{t} belum bisa ditulis di basis data baru: {e}") from e
        finally:
            await coba.rollback()


async def _cocokkan(lama, baru, milik: list[str], salinan: list[str]) -> None:
    lewati = {f"{AWALAN}salinan_perubahan", f"{AWALAN}salinan_sumber", "timbangan_versi_tiket", "arus_proses_terpadu",
              *STATISTIK}
    baris = 0
    for t in [*milik, *salinan]:
        if t in lewati:
            continue
        syarat = "true"
        if t == "setelan_pabrik":
            syarat = "kunci = 'ruang_data_perusahaan'"
        elif t in KIRIM and KIRIM[t].hanya:
            syarat = " AND ".join(f"{k} = '{v}'" for k, v in KIRIM[t].hanya.items())
        a, b = await _sidik(baru, t), await _sidik(lama, t, syarat)
        # Salinan PadiFlow boleh bergerak selama penyalinan; harga sengaja
        # dibuang. Keduanya dicocokkan pekerja salinan sesudah menyala.
        if (t in milik or t in KIRIM) and a != b:
            raise Gagal(f"isi {t} berbeda: {b[0]} baris di lama, {a[0]} di baru")
        baris += a[0]
    for t in ("timbangan_versi_tiket", f"{AWALAN}salinan_perubahan"):
        if await baru.fetchval(f"SELECT count(*) FROM {t}") != await lama.fetchval(f"SELECT count(*) FROM {t}"):
            raise Gagal(f"jumlah {t} berbeda")
    for r in await lama.fetch("SELECT sequencename s, last_value v FROM pg_sequences WHERE sequencename LIKE 'timbangan_%'"):
        if await baru.fetchval("SELECT last_value FROM pg_sequences WHERE sequencename = $1", r["s"]) != r["v"]:
            raise Gagal(f"nomor urut {r['s']} berbeda")
    # Peringatan pg_restore bisa berarti indeks atau pemicunya tertinggal.
    # Dibandingkan menurut nama: Postgres menulis ulang bunyi CHECK saat dipulihkan.
    for apa, sql in (("indeks", "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename = ANY($1)"),
                     ("pemicu", "SELECT tgrelid::regclass || '.' || tgname FROM pg_trigger WHERE NOT tgisinternal "
                                "AND tgname <> 'salinan_catat' AND tgrelid::regclass::text = ANY($1)"),
                     ("ikatan", "SELECT conrelid::regclass || '.' || conname FROM pg_constraint "
                                "WHERE conrelid::regclass::text = ANY($1) AND (contype <> 'f' OR confrelid::regclass::text = ANY($2))")):
        arg = [[*milik, *(salinan if apa == "indeks" else [])], *([[*milik, *salinan]] if apa == "ikatan" else [])]
        if hilang := {x[0] for x in await lama.fetch(sql, *arg)} - {x[0] for x in await baru.fetch(sql, *arg)}:
            raise Gagal(f"{len(hilang)} {apa} tidak ikut tersalin: {sorted(hilang)[0][:200]}")
    kg = "SELECT count(*), coalesce(sum(netto_timbangan_kg), 0) FROM timbangan_transaksi"
    j, total = await baru.fetchrow(kg)
    if (j, total) != tuple(await lama.fetchrow(kg)):
        raise Gagal("jumlah atau berat tiket berbeda")
    kata(f"cocok: {baris} baris, {j} tiket, netto {total} kg")


async def pindah() -> None:
    lama_url, baru_url = _url("DATABASE_URL"), _url("TERAFLOW_DATABASE_URL")
    c = await _sambung(baru_url)
    try:
        if await _ada(c, "timbangan_transaksi") and await c.fetchval(
                "SELECT obj_description('public'::regnamespace)") == "teraflow":
            kata("sudah memakai basis data sendiri")
            return
        isi = await _tabel(c)
        if isi and await c.fetchval("SELECT obj_description('public'::regnamespace)") != BELUM:
            raise Gagal("basis data baru tidak kosong; pakai Postgres yang baru dibuat")
        if isi:
            await c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    finally:
        await c.close()
    # Penyalinan butuh skema terbaru di basis data lama lebih dulu.
    if subprocess.call([sys.executable, "-m", "scripts.siapkan_skema"]) != 0:
        raise Gagal("skema basis data lama belum bisa diselaraskan")
    await salin(lama_url, baru_url)


async def jaga() -> None:
    """Tanpa TERAFLOW_DATABASE_URL: jangan menyala di atas basis data yang sudah ditinggalkan."""
    c = await _sambung(_url("DATABASE_URL"))
    try:
        if tujuan := await _tanda(c):
            raise Gagal(f"TeraFlow sudah pindah ke basis data {tujuan}. Setel lagi TERAFLOW_DATABASE_URL, atau ikuti "
                        "langkah kembali di docs/basis-data-sendiri.md")
    finally:
        await c.close()


async def _cabut_pagar(c) -> None:
    async with c.transaction():
        await c.execute("SET LOCAL lock_timeout = '30s'")
        for t in PAGAR_LAMA:
            await c.execute(f"DROP TRIGGER IF EXISTS {AWALAN}salinan_pagar ON {t}")
        await c.execute("DELETE FROM timbangan_sambungan WHERE nama = $1", PINDAH)


async def kembali() -> None:
    """Kembali ke basis data lama, selama yang baru belum menerima perubahan tiket."""
    lama, baru = await _sambung(_url("DATABASE_URL")), await _sambung(_url("TERAFLOW_DATABASE_URL"))
    try:
        if not await _tanda(lama):
            return
        if n := await baru.fetchval(f"""SELECT count(*) FROM {AWALAN}salinan_perubahan
                WHERE tabel LIKE 'timbangan\\_%' AND tabel NOT IN ('timbangan_akun', 'timbangan_audit')
                  AND xid > (SELECT nilai::bigint FROM timbangan_sambungan WHERE nama = $1)""", SEJAK):
            raise Gagal(f"{n} catatan timbang sudah berubah di basis data baru; kembali sekarang akan menghilangkannya")
        await baru.execute(f"COMMENT ON SCHEMA public IS '{BELUM}'")
        await _cabut_pagar(lama)
        kata("TeraFlow kembali memakai basis data lama")
    finally:
        await lama.close()
        await baru.close()


def main() -> None:
    sendiri = bool(os.environ.get("TERAFLOW_DATABASE_URL"))
    try:
        asyncio.run(jaga() if not sendiri else kembali() if os.environ.get("TERAFLOW_KEMBALI") == "ya" else pindah())
    except Gagal as e:
        kata(f"BERHENTI: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
