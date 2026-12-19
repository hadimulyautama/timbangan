"""Plain BEBAS transport: existing HTML, UUID receipts, no local queue."""
import os
from app.timbangan import riwayat_rust as rr
FLAG = "TERAFLOW_RUST_PLAIN_BEBAS"
NATIVE_FLAG = "TERAFLOW_NATIVE_PLAIN_BEBAS_RECEIPT"
def available(capability):
 return (os.getenv(FLAG,"1")=="1" and os.getenv(NATIVE_FLAG,"1")=="1"
         and isinstance(rr._KEMAMPUAN,dict) and rr._KEMAMPUAN.get(capability) is True)
def response(request,form,data,status=200,ident=None):
 from app.timbangan.barang_masuk.write import native_plain as n
 if status==200:return n._answer(data)
 if status==422:
  from app.timbangan.web import redirect
  return redirect("/tiket/"+str(ident) if ident else "/timbang/BEBAS",err=data.get("pesan","Isian tidak sah."))
 return n._hold(request,list(form.multi_items()),ident=ident,message=data.get("pesan"),status_code=status,retry=status==503)
def native_status():
 return "native-ready" if os.getenv(NATIVE_FLAG,"1")=="1" else "replay-only"
