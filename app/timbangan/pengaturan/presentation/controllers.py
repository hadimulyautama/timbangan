"""Transitional HTTP adapter: existing session/domain stay canonical."""
import os
from starlette.responses import HTMLResponse
from app.timbangan.antrean.presentation.controllers import DIST, canonical_assets

def siap():
    # Opt-in until exact image and runtime gates are complete.
    return os.environ.get("TERAFLOW_REACT_PENGATURAN", "0") == "1" and (DIST / "index.html").is_file()

def shell(request, *, account=False, system=False, operational=False):
    source = (DIST / "index.html").read_text()
    source = source.replace("Partai kecil · TeraFlow", "Akun saya · TeraFlow" if account else "Pengaturan · TeraFlow")
    source = source.replace("<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>", "<h1>Akun saya</h1><p>Memuat akun…</p>" if account else "<h1>Pengaturan</h1><p>Memuat kategori…</p>")
    source = source.replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>', '<a href="/timbangan/pengaturan?bagian=akun&amp;mode=native">Buka akun lama</a>' if account else '<a href="/timbangan/pengaturan?mode=native">Buka pengaturan lama</a>')
    if system:
        source = source.replace("Pengaturan · TeraFlow", "Sistem &amp; operasional · TeraFlow")
        source = source.replace("<h1>Pengaturan</h1><p>Memuat kategori…</p>", "<h1>Sistem &amp; operasional</h1><p>Memuat sistem…</p>")
        source = source.replace('/timbangan/pengaturan?mode=native', '/timbangan/pengaturan?bagian=sistem&amp;mode=native')
        source = source.replace('Buka pengaturan lama', 'Buka sistem lama')
    if operational:
        source=source.replace("Pengaturan · TeraFlow","Alat &amp; batas operasional · TeraFlow")
        source=source.replace("<h1>Pengaturan</h1><p>Memuat kategori…</p>","<h1>Alat &amp; batas operasional</h1><p>Memuat parameter…</p>")
        source=source.replace('/timbangan/pengaturan?mode=native','/timbangan/pengaturan?bagian=operasional&amp;mode=native')
        source=source.replace('Buka pengaturan lama','Buka operasional lama')
    from app.timbangan.web import VERSI
    source = canonical_assets(source, request).replace("</head>", f'<link rel="stylesheet" href="/timbangan/static/pengaturan.css?v={VERSI}"><script src="/timbangan/static/pengaturan.js?v={VERSI}"></script></head>')
    return HTMLResponse(source, headers={"Cache-Control": "no-store", "X-TeraFlow-Frontend": "react-pengaturan-v1"})

def siap_akun():
    return os.environ.get("TERAFLOW_REACT_PENGATURAN_AKUN", "0") == "1" and (DIST / "index.html").is_file()

def siap_operasional():
    return os.getenv("TERAFLOW_REACT_OPERASIONAL",os.getenv("TERAFLOW_REACT_PENGATURAN","0"))=="1" and (DIST/"index.html").is_file()
