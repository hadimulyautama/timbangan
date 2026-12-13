"""Presentation only: feature selection, HTML shell and REST serialization."""
import os
from urllib.parse import urlencode
from starlette.responses import HTMLResponse
from app.timbangan.antrean.presentation.controllers import DIST,canonical_assets,respons

def siap():
    return os.environ.get("TERAFLOW_REACT_OPERATOR","0")=="1" and (DIST/"index.html").is_file()

def shell(request,kind):
    source=(DIST/"index.html").read_text()
    history=kind=="riwayat"
    title="Riwayat Timbang" if history else "Tiket Aktif"
    fallback="/timbangan/transaksi" if history else "/timbangan/tiket"
    params=dict(request.query_params);params["mode"]="native"
    if not history:params["tab"]="truk"
    fallback+="?"+urlencode(params)
    source=source.replace("Partai kecil · TeraFlow",title+" · TeraFlow")
    source=source.replace("<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>","<h1>"+title+"</h1><p>Memuat daftar…</p>")
    import html
    source=source.replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>','<a href="'+html.escape(fallback,quote=True)+'">Buka tampilan lama</a>')
    source=canonical_assets(source,request)
    if history:
        from app.timbangan.web import VERSI
        css=''.join('<link rel="stylesheet" href="/timbangan/static/'+name+'.css?v='+str(VERSI)+'">' for name in ('panduan','riwayat-kontrol'))
        source=source.replace('</head>',css+'</head>')
    return HTMLResponse(source,headers={"Cache-Control":"private, no-store","X-TeraFlow-Frontend":"react-operator-v1"})

async def riwayat(request,akun,db):
    from ..business.reads import baca_riwayat
    from sqlalchemy.exc import SQLAlchemyError
    from app.timbangan.antrean.business.services import SesiBerubah
    try:
        data,reader=await baca_riwayat(request,akun,db)
        response=respons(data);response.headers['X-TeraFlow-Riwayat-Reader']=reader
        return response
    except SesiBerubah as exc:
        return respons({"code":"SESSION_CHANGED","message":str(exc)},409)
    except SQLAlchemyError:
        import logging
        logging.getLogger(__name__).exception("Riwayat operator read unavailable")
        return respons({"code":"READ_UNAVAILABLE","message":"Riwayat belum dapat dibaca. Coba lagi."},503)

async def truk(request,akun,halaman,batas,q,kegiatan):
    from ..business.reads import baca_truk
    from sqlalchemy.exc import SQLAlchemyError
    from app.timbangan.antrean.business.services import SesiBerubah,FilterTidakSah
    try:
        data,reader=await baca_truk(request,akun,halaman,batas,q,kegiatan)
        response=respons(data);response.headers['X-TeraFlow-Antrean-Reader']=reader
        return response
    except FilterTidakSah as exc:return respons({'code':'INVALID_FILTER','message':str(exc)},422)
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except SQLAlchemyError:
        import logging
        logging.getLogger(__name__).exception('Truk operator read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Tiket Aktif belum dapat dibaca. Coba lagi.'},503)
