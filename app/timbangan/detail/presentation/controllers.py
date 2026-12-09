import os
from fastapi import Request
from starlette.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan.antrean.presentation.controllers import DIST,scope,respons
from app.timbangan.antrean.business.services import SesiBerubah
from app.timbangan.detail.business import services

def siap():return os.getenv('TERAFLOW_REACT_DETAIL','1')=='1' and (DIST/'index.html').is_file()
def shell():return FileResponse(DIST/'index.html',headers={'Cache-Control':'no-store','X-TeraFlow-Frontend':'react-detail-v1'})

async def baca(request:Request,actor,ident,repo,policy,version=1):
    try:
        try:ident=int(ident)
        except (ValueError,TypeError):return respons({'code':'INVALID_ID','message':'Nomor tiket tidak sah.'},422)
        stamp=scope(request,actor)
        raw,reader,permits=await services.baca(repo,actor,ident,stamp,request.headers.get('x-teraflow-scope'),policy)
        if raw['state']=='missing':return respons({'code':'NOT_FOUND','message':'Tiket tidak ditemukan.'},404)
        back=services.kembali(request.query_params.get('kembali',''),ident if version==3 else None)
        from urllib.parse import urlencode
        native=f'/timbangan/transaksi/{ident}?'+urlencode({'mode':'native','kembali':back})
        data={'contract':version,'scope':stamp,**raw,'native_href':native,'back_href':back,'actions':[]}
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
