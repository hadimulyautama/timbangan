from urllib.parse import urlencode
import os
from fastapi import Request
from starlette.responses import HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan.antrean.presentation.controllers import DIST,scope,respons,canonical_assets
from app.timbangan.antrean.business.services import SesiBerubah
from app.timbangan.detail.business import services

def siap():return os.getenv('TERAFLOW_REACT_DETAIL','1')=='1' and (DIST/'index.html').is_file()
def shell(request=None,*,linked_shipping_id=None,linked_pk_id=None,supplier_return_id=None,customer_return_id=None):
    # Presentation only; the existing reader, authorization and writers stay put.
    import html
    source=(DIST/'index.html').read_text()
    source=source.replace('Partai kecil · TeraFlow','Detail Tiket · TeraFlow')
    source=source.replace('<h1>Tiket Aktif</h1><p>Memuat daftar Partai kecil…</p>', '<h1>Detail Tiket</h1><p>Memuat rincian tiket…</p>')
    params=dict(request.query_params) if request is not None else {}
    params['mode']='native'
    path=request.url.path if request is not None else '/timbangan/transaksi'
    fallback=path+'?'+urlencode(params)
    source=source.replace('<a href="/timbangan/tiket?tab=truk">Kembali ke Tiket Aktif</a>', '<a href="'+html.escape(fallback,quote=True)+'">Buka rincian lama</a>')
    from app.timbangan.barang_masuk.presentation.controllers import siap as siap_masuk
    if siap_masuk():source=source.replace('</head>','<meta name="teraflow-inbound-ui" content="1"></head>')
    if linked_shipping_id is not None:source=source.replace('</head>',f'<meta name="teraflow-linked-shipping" content="{int(linked_shipping_id)}"></head>')
    if customer_return_id is not None:source=source.replace('</head>',f'<meta name="teraflow-customer-return" content="{int(customer_return_id)}"></head>')
    if supplier_return_id is not None:source=source.replace('</head>',f'<meta name="teraflow-supplier-return" content="{int(supplier_return_id)}"></head>')
    if linked_pk_id is not None:source=source.replace('</head>',f'<meta name="teraflow-linked-pk" content="{int(linked_pk_id)}"></head>')
    if siap_transfer():source=source.replace('</head>','<meta name="teraflow-detail-transfer" content="1"></head>')
    return HTMLResponse(canonical_assets(source,request),headers={'Cache-Control':'no-store','X-TeraFlow-Frontend':'react-detail-v1'})

async def baca(request:Request,actor,ident,repo,policy,version=1,contract=None,allow_home=False):
    try:
        try:ident=int(ident)
        except (ValueError,TypeError):return respons({'code':'INVALID_ID','message':'Nomor tiket tidak sah.'},422)
        stamp=scope(request,actor)
        raw,reader,permits=await services.baca(repo,actor,ident,stamp,request.headers.get('x-teraflow-scope'),policy)
        if raw['state']=='missing':return respons({'code':'NOT_FOUND','message':'Tiket tidak ditemukan.'},404)
        back=services.kembali(request.query_params.get('kembali','/timbangan/' if allow_home else ''),ident if version==3 else None,allow_home=allow_home)
        from urllib.parse import urlencode
        native=f'/timbangan/transaksi/{ident}?'+urlencode({'mode':'native','kembali':back})
        data={'contract':contract if contract is not None else version,'scope':stamp,**raw,'native_href':native,'back_href':back,'actions':[]}
        if raw['state']=='detail':
            t=data['ticket']
            if version==3:
                t.setdefault('pemeriksaan',None)
                if t['pemeriksaan'] is not None:
                    from app.timbangan.routes.transaksi import KATEGORI_HASIL
                    p=t['pemeriksaan'];p['kategori_label']=KATEGORI_HASIL.get(p['kategori_hasil'],p['kategori_hasil'] or 'Belum tercatat')
            if t['status_tiket']=='TERBUKA' and t['status_transaksi']=='AKTIF':
                partai=t['cara_timbang']=='PARTAI'
                data['actions'].append({'label':'Lanjutkan partai' if partai else 'Lanjutkan timbang kedua','href':f"/timbangan/{'partai' if partai else 'tiket'}/{ident}?"+urlencode({'kembali':back})})
            if permits['correct']:data['actions'].append({'label':'Koreksi','href':f'/timbangan/transaksi/{ident}/koreksi'})
            if t['status_tiket']=='SELESAI' and t['status_transaksi']=='AKTIF':data['actions'].append({'label':'Cetak dan bagikan','href':native})
            if permits['other']:data['actions'].append({'label':'Tindakan lainnya','href':native+'#tindakan'})
            data['lock_reason']=permits['reason']
        response=respons(data,reader=reader)
        response.headers['X-TeraFlow-Detail-Reader']=reader
        return response
    except SesiBerubah as e:return respons({'code':'SESSION_CHANGED','message':str(e)},409)
    except ValueError as e:return respons({'code':'INVALID_ID','message':str(e)},422)
    except SQLAlchemyError:
        import logging
        logging.getLogger(__name__).exception('Detail read unavailable')
        return respons({'code':'READ_UNAVAILABLE','message':'Rincian belum dapat dibaca. Coba lagi.'},503)

from app.timbangan.detail.business import pengiriman_read
from app.timbangan.detail.business.status_pengiriman import StatusTakTersedia
async def baca_pengiriman(request, a, id, repo, provider, identity, policy):
    stamp=scope(request,a)
    if request.headers.get('x-teraflow-scope') not in (None,stamp):return respons({'code':'SESSION_CHANGED','message':'Sesi berubah. Muat ulang rincian.'},409)
    try:
        ident=int(id)
        if not 1<=ident<=2147483647:raise ValueError()
    except (ValueError,TypeError):return respons({'code':'INVALID_ID','message':'Nomor tiket tidak sah.'},422)
    back=services.kembali(request.query_params.get('kembali',''),ident)
    native=f'/timbangan/transaksi/{ident}?'+urlencode({'mode':'native','kembali':back})
    try:
        raw,reader,permits=await pengiriman_read.baca(ident,a,repo,provider,identity,policy)
        if raw['state']=='missing':return respons({'code':'NOT_FOUND','message':'Tiket tidak ditemukan.'},404)
        data={'contract':1,'scope':stamp,**raw,'native_href':native,'back_href':back,'actions':[]}
        if raw['state']=='detail':
            t=data['ticket']
            from app.config import settings
            from urllib.parse import urlsplit
            origin=urlsplit(settings.produksi_web_url)
            t['pengiriman']['produksi_web_url']=settings.produksi_web_url if origin.scheme in ('https','http') and origin.hostname and not origin.username and not origin.password and not origin.query and not origin.fragment else None
            if permits['correct']:data['actions'].append({'label':'Koreksi','href':f'/timbangan/transaksi/{ident}/koreksi'})
            data['actions'].append({'label':'Cetak dan bagikan','href':native})
            if permits['other']:data['actions'].append({'label':'Tindakan lainnya','href':native+'#tindakan'})
            data['lock_reason']=permits['reason']
        response=respons(data,reader=reader);response.headers['X-TeraFlow-Detail-Reader']=reader;return response
    except (SQLAlchemyError,ValueError,TypeError,KeyError,StatusTakTersedia):return respons({'code':'READ_UNAVAILABLE','message':'Rincian belum dapat dibaca. Coba lagi.'},503)

def siap_transfer():return os.getenv('TERAFLOW_REACT_DETAIL_TRANSFER','0')=='1' and siap()

async def baca_transfer(request,a,ident):
    from app.timbangan.detail.persistence.repositories import Transfer
    from app.timbangan.detail.legacy import CanonicalPolicy
    response=await baca(request,a,ident,Transfer(a),CanonicalPolicy(),version=3,contract=1,allow_home=True)
    if response.status_code==200:
        import json
        from app.config import settings
        from urllib.parse import urlsplit
        data=json.loads(response.body)
        if data.get('ticket') is not None:
            origin=urlsplit(settings.produksi_web_url)
            data['ticket']['transfer']['padi_href']=settings.produksi_web_url.rstrip('/')+'/pekerjaan' if origin.scheme in ('http','https') and origin.hostname and not origin.username and not origin.password and not origin.query and not origin.fragment else None
            data['ticket']['transfer']['audit_href']='/timbangan/audit' if a.role=='SUPERADMIN' else None
        result=respons(data,reader=response.headers.get('X-TeraFlow-Detail-Reader','native'))
        result.headers['X-TeraFlow-Detail-Reader']=response.headers.get('X-TeraFlow-Detail-Reader','native')
        return result
    return response
