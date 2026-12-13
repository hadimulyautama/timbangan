"""Transitional repository: retains the canonical Native/Rust-master readers."""
from . import dao

async def baca(db, akun):
    return await dao.model(db, akun)
