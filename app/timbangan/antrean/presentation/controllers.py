from __future__ import annotations
import hashlib, hmac, json, os, html
from pathlib import Path
import logging
from sqlalchemy.exc import SQLAlchemyError
from fastapi import Request
from starlette.responses import HTMLResponse, JSONResponse
from app.config import settings
from app.timbangan.security import NAMA_COOKIE, _kunci
from app.timbangan.business.services.legacy_session import scope
from app.timbangan.antrean.business import use_cases
from app.timbangan.antrean.business.services import Filter, FilterTidakSah, SesiBerubah

DIST=Path(__file__).resolve().parents[4]/'frontend'/'dist'
def siap():return os.environ.get('TERAFLOW_REACT_ANTREAN','1')=='1' and (DIST/'index.html').is_file()
def canonical_assets(source,request=None):
    import os
    from app.timbangan.web import VERSI
    from app.timbangan.config import tsettings
    styles=('app','komponen-portal','teraflow','beranda-tiket','luring','riwayat','laporan','laporan-rekap','kerangka','panduan','riwayat-kontrol','pengaturan','shell-navigation')
    assets='<script>try{var w=Number(localStorage.getItem("hmu.sidebar.lebar.timbangan"));if(Number.isFinite(w)&&w>0)document.documentElement.style.setProperty("--sidebar",Math.max(220,Math.min(420,Math.round(w)))+"px")}catch(_){}</script>'
    assets+=''.join(f'<link rel="stylesheet" href="/timbangan/static/{name}.css?v={html.escape(str(VERSI),quote=True)}">' for name in styles)
    assets+='<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&amp;display=swap">'
    assets+=f'<meta name="teraflow-shell-navigation" content="{"1" if os.environ.get("TERAFLOW_SHELL_NAVIGATION","1")=="1" else "0"}">'
    assets+=f'<meta name="teraflow-company" content="{html.escape(tsettings.perusahaan_nama,quote=True)}">'
    count=getattr(getattr(request,'state',None),'jumlah_tiket',0)
    assets+=f'<meta name="teraflow-open-tickets" content="{count if type(count) is int and count>=0 else 0}">'
    source=source.replace('content="#326e45"','content="#f1f5fa"')
    return source.replace('</head>',assets+'</head>').replace('<body>','<body class="padiflow-ui pd-timbang terik"><script>try{document.body.classList.toggle("terik",localStorage.getItem("pd.tema.timbang")!=="dark")}catch(_){}</script>')
def shell(request=None):return HTMLResponse(canonical_assets((DIST/'index.html').read_text(),request),headers={'Cache-Control':'no-store','X-TeraFlow-Frontend':'react-antrean-v1'})
def respons(data,status=200,reader=None):
    headers={'Cache-Control':'no-store','Vary':'Cookie, X-TeraFlow-Scope'}
    if reader:headers['X-TeraFlow-Antrean-Reader']=reader
    return JSONResponse(data,status_code=status,headers=headers)
async def daftar(request:Request,actor,halaman:int,batas:int,q:str,repo,activity_labels):
    try:
        try: halaman,batas=int(halaman),int(batas)
        except (ValueError,TypeError):raise FilterTidakSah("Ukuran atau halaman tidak sah.")
        data,reader=await use_cases.daftar(repo,actor,Filter(halaman,batas,q.strip()),scope=scope(request,actor),expected_scope=request.headers.get('x-teraflow-scope'),activity_labels=activity_labels)
        return respons(data,reader=reader)
    except FilterTidakSah as exc:return respons({'code':'INVALID_FILTER','message':str(exc)},422)
    except SesiBerubah as exc:return respons({'code':'SESSION_CHANGED','message':str(exc)},409)
    except SQLAlchemyError:
        logging.getLogger(__name__).exception('Antrean read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Daftar belum dapat dibaca. Coba lagi.'},503)
async def konteks(request,actor):
    from app.timbangan.web import VERSI
    return respons(use_cases.konteks(actor,scope=scope(request,actor),zona=settings.app_timezone,versi=VERSI))
