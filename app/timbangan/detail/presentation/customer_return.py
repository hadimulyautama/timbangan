"""Read-only HTTP composition; existing actor/session and Native action owner."""
from urllib.parse import urlencode
from sqlalchemy.exc import SQLAlchemyError
from app.timbangan.antrean.presentation.controllers import scope,respons
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.detail.business.services import kembali
from app.timbangan.detail.persistence import customer_return
from app.timbangan.security import butuh_akun
async def read(request,akun,id):
 a=actor(akun);stamp=scope(request,a)
 if request.headers.get('x-teraflow-scope')not in(None,stamp):return respons({'code':'SESSION_CHANGED','message':'Sesi berubah.'},409)
 try:
  ident=int(id)
  if not 1<=ident<=2147483647:raise ValueError()
 except(ValueError,TypeError):return respons({'code':'INVALID_ID','message':'Nomor tiket tidak sah.'},422)
 back=kembali(request.query_params.get('kembali',''),ident);native='/timbangan/transaksi/'+str(ident)+'?'+urlencode({'mode':'native','kembali':back})
 try:
  data=await customer_return.read(ident,akun,lihat=request.cookies.get('produksi_lihat'))
  reader=data.pop('_reader','native-readonly')
  fresh=await butuh_akun(request)
  if scope(request,actor(fresh))!=stamp:return respons({'code':'SESSION_CHANGED','message':'Sesi berubah.'},409)
  if data['state']=='missing':return respons({'code':'NOT_FOUND','message':'Tiket tidak ditemukan.'},404)
  result=respons(dict(contract=1,scope=stamp,**data,native_href=native,back_href=back,lock_reason=None,actions=[dict(label='Rincian lengkap, koreksi dan cetak',href=native)]if data['state']=='detail'else[]))
  result.headers['X-TeraFlow-Detail-Reader']=reader;result.headers['Cache-Control']='private, no-store';return result
 except(SQLAlchemyError,ValueError,TypeError,KeyError,ArithmeticError):return respons({'code':'READ_UNAVAILABLE','message':'Rincian retur pelanggan belum dapat dibaca. Gunakan rincian lama.'},503)
