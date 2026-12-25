"""Tabel salinan di metadata, supaya skema model dan migrasi tetap sepadan."""
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.database import Base

_JSON = JSONB().with_variant(JSON(), "sqlite")


class PerubahanSalinan(Base):
    __tablename__ = "timbangan_salinan_perubahan"
    __table_args__ = (Index("ix_timbangan_salinan_perubahan_urutan", "xid", "tabel", "kunci"),)
    tabel: Mapped[str] = mapped_column(String(63), primary_key=True)
    kunci: Mapped[dict] = mapped_column(_JSON, primary_key=True)
    xid: Mapped[int] = mapped_column(BigInteger, nullable=False)
    dihapus: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class SumberSalinan(Base):
    __tablename__ = "timbangan_salinan_sumber"
    nama: Mapped[str] = mapped_column(String(20), primary_key=True)
    basis: Mapped[str | None] = mapped_column(String(12))
    kursor: Mapped[list] = mapped_column(_JSON, nullable=False, server_default=text("""'[0, "", "{}"]'"""))
    terpisah: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    galat: Mapped[str | None] = mapped_column(Text)
    selisih: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    waktu: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dicocokkan: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PerintahMasuk(Base):
    """Perintah dari PadiFlow yang sudah dikerjakan, supaya kiriman ulang tidak mengulanginya."""
    __tablename__ = "timbangan_perintah"
    kunci: Mapped[str] = mapped_column(String(64), primary_key=True)
    jenis: Mapped[str] = mapped_column(String(20), nullable=False)
    waktu: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
