"""Transitional HTTP adapter: existing session/domain stay canonical."""
import os
from starlette.responses import HTMLResponse
from app.timbangan.antrean.presentation.controllers import DIST, canonical_assets

def siap():
    # Opt-in until exact image and runtime gates are complete.
    return os.environ.get("TERAFLOW_REACT_PENGATURAN", "0") == "1" and (DIST / "index.html").is_file()

def shell(request):
    source = (DIST / "index.html").read_text()
    source = source.replace("Partai kecil · TeraFlow", "Pengaturan · TeraFlow")
    source = source.replace("<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>", "<h1>Pengaturan</h1><p>Memuat kategori…</p>")
    source = source.replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>', '<a href="/timbangan/pengaturan?mode=native">Buka pengaturan lama</a>')
    from app.timbangan.web import VERSI
    source = canonical_assets(source, request).replace("</head>", f'<link rel="stylesheet" href="/timbangan/static/pengaturan.css?v={VERSI}"><script src="/timbangan/static/pengaturan.js?v={VERSI}"></script></head>')
    return HTMLResponse(source, headers={"Cache-Control": "no-store", "X-TeraFlow-Frontend": "react-pengaturan-v1"})
