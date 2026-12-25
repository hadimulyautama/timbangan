"""Tabel versi dan klaim tiket.

Sengaja TIDAK ditaruh di `app/timbangan/models.py` maupun sebagai kolom tiket.
Penulis Rust membandingkan `to_jsonb(tiket)` seutuhnya sebelum menyimpan, dan
beberapa pembaca menyidik berkas model itu; kolom atau baris baru di sana
memindahkan mereka ke jalur lama tanpa pemberitahuan.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, BigInteger, Boolean, CheckConstraint, DateTime, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

DIPEGANG = "dipegang"
TERCATAT = "tercatat"
DILEPAS = "dilepas"

#: Satu-satunya asal klaim: diajukan atau dilaporkan PadiFlow lewat API.
PADIFLOW = "padiflow"


class VersiTiket(Base):
    """Satu baris per tiket, ditulis HANYA oleh pemicu basis data (migrasi 0053).

    Barisnya tetap ada sesudah tiketnya dihapus permanen: tanpa jejak itu,
    salinan di PadiFlow tak pernah tahu bahwa tiketnya sudah tiada.
    """
    __tablename__ = "timbangan_versi_tiket"
    __table_args__ = (Index("ix_timbangan_versi_tiket_urutan", "xid", "transaksi_id"),)

    transaksi_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    versi: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Nomor transaksi Postgres terakhir yang mengubahnya; dasar urutan baca.
    xid: Mapped[int] = mapped_column(BigInteger, nullable=False)
    dihapus: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    waktu: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class KlaimTiket(Base):
    """Tiket ini sedang atau sudah dipakai PadiFlow sebagai dasar catatannya.

    Tanpa foreign key ke tiket: klaim yang sudah dilepas adalah riwayat, dan
    riwayat tidak boleh menahan penghapusan tiket oleh Super Admin.
    """
    __tablename__ = "timbangan_klaim"
    __table_args__ = (
        CheckConstraint("status IN ('dipegang','tercatat','dilepas')", name="ck_timbangan_klaim_status"),
        # Penjaga terakhir: satu tiket, satu pemakai yang hidup.
        Index("uq_timbangan_klaim_hidup", "transaksi_id", unique=True,
              postgresql_where=text("status <> 'dilepas'"), sqlite_where=text("status <> 'dilepas'")),
        Index("ix_timbangan_klaim_transaksi", "transaksi_id"),
    )

    kunci: Mapped[str] = mapped_column(String(64), primary_key=True)
    transaksi_id: Mapped[int] = mapped_column(Integer, nullable=False)
    kode_tiket: Mapped[str] = mapped_column(String(40), nullable=False)
    pemakai: Mapped[str] = mapped_column(String(24), nullable=False)
    versi_tiket: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False)
    #: Kode catatan di PadiFlow, mis. nomor batch. Terisi saat dipastikan tercatat.
    acuan: Mapped[str | None] = mapped_column(String(64))
    alasan_lepas: Mapped[str | None] = mapped_column(Text)
    asal: Mapped[str] = mapped_column(String(12), nullable=False, server_default=PADIFLOW)
    #: Yang perlu diketahui pos timbang tentang pemakaiannya, tanpa bertanya
    #: lagi: retur curah, stok produk, jumlah penerima kiriman.
    rincian: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    #: Pengguna PadiFlow yang memakainya. Tanpa foreign key: akunnya milik sana.
    pelaku_id: Mapped[int | None] = mapped_column(Integer)
    pelaku_nama: Mapped[str | None] = mapped_column(String(120))
    dibuat: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    tercatat_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dilepas_pada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SelisihPenjaga(Base):
    """Riwayat masa peralihan: putusan penjaga klaim yang dulu berbeda dari pembacaan
    tabel PadiFlow. Tidak ditulis lagi sejak Desember 2026; disimpan sebagai bukti."""
    __tablename__ = "timbangan_klaim_selisih"

    transaksi_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    tindakan: Mapped[str] = mapped_column(String(24), primary_key=True)
    lama: Mapped[bool] = mapped_column(Boolean, nullable=False)
    baru: Mapped[bool] = mapped_column(Boolean, nullable=False)
    sebab: Mapped[str] = mapped_column(String(40), nullable=False)
    rincian: Mapped[str | None] = mapped_column(Text)
    #: Mati bila pemeriksaan berikutnya tak menemukannya lagi.
    aktif: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    pertama: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    terakhir: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


#: Pemakaian PadiFlow sudah dilaporkan seluruhnya.
PEMAKAIAN_LENGKAP = "pemakaian_lengkap"


class Sambungan(Base):
    """Keadaan sambungan ke PadiFlow. Bukan setelan: `timbangan_config` dibekukan penulis Rust."""
    __tablename__ = "timbangan_sambungan"

    nama: Mapped[str] = mapped_column(String(40), primary_key=True)
    nilai: Mapped[str | None] = mapped_column(Text)
    waktu: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
