"""Pembaca yang sama untuk HTML lama dan presentasi React, hanya tabel TeraFlow."""
from datetime import date, timedelta
from app.timbangan import service
from app.timbangan.db import hari_ini
from .business.paging import size,page,bounded_page
from urllib.parse import urlencode

async def bahan(db, q):
    f = service.FilterAudit(aksi=q.get("aksi") or None, cari=q.get("cari") or None,
                           akun_id=int(q["oleh"]) if (q.get("oleh") or "").isdigit() else None)
    try:
        f.dari = date.fromisoformat(q["dari"]) if q.get("dari") else hari_ini() - timedelta(days=7)
        f.sampai = date.fromisoformat(q["sampai"]) if q.get("sampai") else hari_ini()
    except ValueError:
        f.dari, f.sampai = hari_ini() - timedelta(days=7), hari_ini()
    per_halaman=size(q.get("per_halaman"))
    total=await service.hitung_audit(db,f)
    halaman=bounded_page(page(q.get("hal")),total,per_halaman)
    orang = await service.daftar_akun(db)
    filters=dict(dari=f.dari.isoformat(),sampai=f.sampai.isoformat(),aksi=f.aksi or "",
                 oleh=str(f.akun_id) if f.akun_id else "",cari=f.cari or "",per_halaman=per_halaman)
    native=q.get("mode")=="native"
    if native:filters["mode"]="native"
    def link(n):return "/timbangan/audit?"+urlencode({**filters,"hal":n})
    return dict(f=f, halaman=halaman, per_halaman=per_halaman,total=total,
                baris=await service.daftar_audit(db, f, batas=per_halaman, offset=(halaman-1)*per_halaman),
                aksi_ada=await service.daftar_aksi_audit(db), orang=orang,
                nama_akun={str(o.id):o.nama for o in orang},
                sebelumnya=link(halaman-1) if halaman>1 else None,
                berikutnya=link(halaman+1) if halaman*per_halaman<total else None,
                mode_native=native,kembali="/timbangan/pengaturan?bagian=pengguna")
