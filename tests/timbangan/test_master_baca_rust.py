"""Kontrak defensif modul baca; aturan Simpan tetap milik layanan kanonis."""
from copy import deepcopy
from dataclasses import asdict
from types import SimpleNamespace

import pytest

from app.timbangan import logic, master_baca as module, riwayat_rust as reader


def payload():
    codes = ("BROKEN", "BROKEN_MASUK")
    aturan = {k: asdict(logic.JENIS_PETA[k]) for k in codes}
    rows = [{**aturan[k], "id": i, "status": "aktif", "urutan": i,
             "catatan": None, "created_at": None, "updated_at": None}
            for i, k in enumerate(codes, 1)]
    return dict(contract=1, semua=rows, aktif=deepcopy(rows),
                pilihan={a: [k for k in codes if aturan[k]["arah"] in (a, logic.BEBAS)] for a in module.ARAH},
                jasa=[k for k in codes if aturan[k]["arah"] == logic.MASUK and aturan[k]["boleh_jasa"]],
                aturan=aturan, tara={k: logic.JENIS_PETA[k].tara_default() for k in codes})


def test_kontrak_menjaga_angka_dan_aturan_kanonis():
    data = payload()
    model = module._decode(data)
    assert model.peta == {k: logic.JENIS_PETA[k] for k in data["aturan"]}
    assert [r.kode for r in model.daftar()] == [r["kode"] for r in data["aktif"]]
    assert model.tara == data["tara"]
    assert [r.kode for r in model.daftar(arah=logic.MASUK)] == [k for k in data["aturan"] if logic.JENIS_PETA[k].arah in (logic.MASUK, logic.BEBAS)]
    assert [r.kode for r in model.jasa] == data["jasa"]
    with pytest.raises(module.service.LayananError, match="tidak dikenal"):
        model.aturan("TIDAK_ADA")


@pytest.mark.parametrize("change", [
    lambda d: d.update(contract=True),
    lambda d: d["tara"].update(BROKEN=999),
    lambda d: d["aturan"]["BROKEN"].update(rahasia=1),
    lambda d: d["aturan"]["BROKEN"].update(tara_tetap_kg=float("nan")),
    lambda d: d["pilihan"]["MASUK"].append("BROKEN"),
    lambda d: d["jasa"].append("BROKEN"),
    lambda d: d["aktif"].append(deepcopy(d["aktif"][0])),
    lambda d: d["semua"][0].pop("catatan"),
    lambda d: d["aktif"][0].update(id=True),
    lambda d: d["aktif"][0].update(status="nonaktif"),
])
def test_respons_rusak_ditolak_utuh(change):
    data = payload(); change(data)
    with pytest.raises((ValueError, TypeError)):
        module._decode(data)


@pytest.mark.parametrize("state", ["transaction", "dirty", "unknown-isolation", "repeatable", "sqlite"])
async def test_sesi_tidak_aman_tidak_mengirim_rpc(monkeypatch, state):
    monkeypatch.setattr(reader, "_KLIEN", SimpleNamespace(get=lambda *_: (_ for _ in ()).throw(AssertionError("RPC tidak boleh dipanggil"))))
    monkeypatch.setattr(reader, "_KUNCI", b"fixture")
    monkeypatch.setattr(reader, "_PROSES", SimpleNamespace(returncode=None))
    dialect = SimpleNamespace(name="sqlite" if state == "sqlite" else "postgresql", default_isolation_level=None if state == "unknown-isolation" else "READ COMMITTED")
    bind = SimpleNamespace(dialect=dialect, get_execution_options=lambda: {"isolation_level": "REPEATABLE READ"} if state == "repeatable" else {})
    db = SimpleNamespace(get_bind=lambda: bind, in_transaction=lambda: state == "transaction", new=set(), dirty={1} if state == "dirty" else set(), deleted=set())
    assert await module.baca(db, SimpleNamespace(id=1, role="PETUGAS")) is None
