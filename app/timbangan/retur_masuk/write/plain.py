"""Plain manual returns, preserving each direction and existing zero-tara rule."""
import os
from types import SimpleNamespace
from app.timbangan import riwayat_rust as rr
from . import policy,policy_outgoing
FLAG="TERAFLOW_RUST_PLAIN_RETURN"
NATIVE_FLAG="TERAFLOW_NATIVE_PLAIN_RETURN_RECEIPT"
FAMILIES=("return_incoming","return_outgoing")
def module(family):return policy if family=="return_incoming"else policy_outgoing
def available(family,stage="first"):
 return(family in FAMILIES and os.getenv(FLAG,"1")=="1"and os.getenv(NATIVE_FLAG,"1")=="1"
  and isinstance(rr._KEMAMPUAN,dict)and rr._KEMAMPUAN.get(("first_"if stage=="first"else"second_")+family+"_plain_v1")is True)
def native_status():return"native-ready"if os.getenv(NATIVE_FLAG,"1")=="1"else"replay-only"
def first_scope(kw,form,family):
 if family not in FAMILIES:return False
 kind=module(family).KIND;party=str(form.get("supplier_id",""))
 return(str(kw["jenis_kode"])==kind and kw["request"].url.path==f"/timbangan/timbang/{kind}"
  and form.get("cara_timbang","DUA_KALI")=="DUA_KALI"and party.isdigit()and int(party)>0
  and not any(str(form.get(k,"")).strip()for k in("kode","pihak_nama","jasa","jasa_id","pelanggan_id","transfer_asal","transfer_tujuan","lintasan_format","pengiriman_pk_id","siklus_pengiriman_id","segel_siklus")))
async def rule_supported(db,kind,family):
 from app.timbangan import service
 return family in FAMILIES and kind==module(family).KIND and module(family).rule_supported(await service.aturan_untuk(db,kind))
def ticket_scope(snapshot,family):
 if not snapshot or family not in FAMILIES:return False
 try:
  ticket=SimpleNamespace(**snapshot["ticket"],muatan=[SimpleNamespace(**m)for m in snapshot["cargo"]])
  return module(family).ticket_supported(ticket)
 except(ValueError,TypeError,AttributeError,KeyError):return False
def family_of(snapshot):return next((f for f in FAMILIES if ticket_scope(snapshot,f)),None)
def response(request,form,data,status=200,ident=None):
 from app.timbangan.mandiri_plain import response as common
 return common(request,form,data,status,ident)
