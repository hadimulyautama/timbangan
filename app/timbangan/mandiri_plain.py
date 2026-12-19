"""HTML Titipan/no-order and manual Transfer; no transport conversion."""
import json,os
from app.timbangan import logic,service,riwayat_rust as rr
FLAG="TERAFLOW_RUST_PLAIN_MANDIRI"
NATIVE_FLAG="TERAFLOW_NATIVE_PLAIN_MANDIRI_RECEIPT"
KINDS=("GABAH_BASAH","GABAH_KERING","BERAS_PK","BERAS_MASUK")
def available(family,stage="first"):
 cap=("first_"+family+"_plain_v1")if stage=="first"else("second_"+family+"_plain_v1")
 return os.getenv(FLAG,"1")=="1" and os.getenv(NATIVE_FLAG,"1")=="1" and isinstance(rr._KEMAMPUAN,dict) and rr._KEMAMPUAN.get(cap)is True
def native_status():return "native-ready"if os.getenv(NATIVE_FLAG,"1")=="1"else"replay-only"
def first_scope(kw,form,family):
 kind=str(kw["jenis_kode"]);path=kw["request"].url.path
 if form.get("cara_timbang","DUA_KALI")!="DUA_KALI":return False
 if family=="jasa":
  party=str(form.get("pelanggan_id",""))
  return(kind in KINDS and path==f"/timbangan/jasa/{kind}" and party.isdigit()and int(party)>0
   and not any(str(form.get(k,"")).strip()for k in ("kode","pihak_nama","supplier_id","jasa_id","transfer_asal","transfer_tujuan","lintasan_format","pengiriman_pk_id","siklus_pengiriman_id","segel_siklus")))
 return(family=="transfer"and kind=="TRANSFER"and path=="/timbangan/timbang/TRANSFER"and str(form.get("lintasan_format",""))=="1"
  and bool(form.get("transfer_asal"))and bool(form.get("transfer_tujuan"))
  and not any(str(form.get(k,"")).strip()for k in ("kode","pihak_nama","supplier_id","pelanggan_id","jasa_id","jasa","pengiriman_pk_id","siklus_pengiriman_id","segel_siklus")))
async def rule_supported(db,kind,family):
 rule=await service.aturan_untuk(db,kind)
 if family=="jasa":return rule.kode in KINDS and rule.arah==logic.MASUK and rule.boleh_jasa
 from app.timbangan.transfer_ui.write.policy import rule_supported as valid
 return valid(rule)
def ticket_scope(snapshot,family):
 if not snapshot:return False
 t=snapshot["ticket"]
 if t["cara_timbang"]!="DUA_KALI"or any(t.get(k)is not None for k in ("jasa_id","pengiriman_pk_id","pengiriman_snapshot","purchase_batch_id","pk_purchase_batch_id")):return False
 try:rule=json.loads(t["aturan_snapshot"])
 except(ValueError,TypeError):return False
 if family=="jasa":
  return(t["arah"]==logic.MASUK and t["jenis_kode"]in KINDS and t["jasa"]and t["supplier_id"]is None and(t["pelanggan_id"]or 0)>0 and t["pihak_nama"]is None and t["lintasan_transfer"]is None and isinstance(rule,dict)and rule.get("kode")==t["jenis_kode"]and rule.get("arah")==logic.MASUK and rule.get("boleh_jasa")is True)
 from app.timbangan.transfer_ui.write.policy import route_supported
 return(family=="transfer"and t["arah"]==logic.TRANSFER and t["jenis_kode"]=="TRANSFER"and not t["jasa"]and t["supplier_id"]is None and t["pelanggan_id"]is None
  and not t["terkunci"]and route_supported(t["lintasan_transfer"])and isinstance(rule,dict)and rule.get("kode")=="TRANSFER"and rule.get("arah")==logic.TRANSFER and rule.get("sumber_tara")==logic.TARA_MANUAL and rule.get("acuan")==logic.ACUAN_TIDAK_ADA and rule.get("ambang_jenis")==logic.AMBANG_TIDAK_ADA)
def family_of(snapshot):
 return next((f for f in ("jasa","transfer")if ticket_scope(snapshot,f)),None)
def response(request,form,data,status=200,ident=None):
 from app.timbangan.barang_masuk.write import native_plain as n
 if status==200:return n._answer(data)
 if status==422:
  from app.timbangan.web import redirect
  path=f"/tiket/{ident}"if ident else request.url.path.removeprefix("/timbangan")
  return redirect(path,err=data.get("pesan","Isian tidak sah."))
 return n._hold(request,list(form.multi_items()),ident=ident,message=data.get("pesan"),status_code=status,retry=status==503)
