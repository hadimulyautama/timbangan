"""Only the existing manual G1-to-G2 route; linked PK and free-text legacy remain Native."""
import json,math
from app.timbangan import logic

def rule_supported(rule):
 return rule is not None and rule.kode=='TRANSFER'and rule.arah==logic.TRANSFER and rule.acuan==logic.ACUAN_TIDAK_ADA and rule.sumber_tara==logic.TARA_MANUAL and rule.ambang_jenis==logic.AMBANG_TIDAK_ADA

def route_supported(v):
 if not isinstance(v,dict)or set(v)!={'versi','asal','tujuan'}or type(v.get('versi'))is not int or v.get('versi')!=1:return False
 a,b=v.get('asal'),v.get('tujuan')
 if not isinstance(a,dict)or set(a)!={'gudang_id','nama'}or not isinstance(b,dict)or set(b)!={'gudang_id','silo_id','pilihan','nama'}:return False
 valid=lambda x:type(x)is int and 0<x<=2147483647
 return(valid(a.get('gudang_id'))and valid(b.get('gudang_id'))and a['gudang_id']!=b['gudang_id']and isinstance(a.get('nama'),str)and bool(a['nama'])and isinstance(b.get('nama'),str)and bool(b['nama'])and((b['silo_id']is None and b['pilihan']==f"gudang:{b['gudang_id']}")or(valid(b['silo_id'])and b['pilihan']==f"silo:{b['silo_id']}")))

def ticket_supported(t):
 from app.timbangan import service
 return(t.timbang1_kg is not None and math.isfinite(float(t.timbang1_kg))and float(t.timbang1_kg)>0 and len(t.muatan)==1 and t.muatan[0].jenis_kode=='TRANSFER'and not getattr(t,'terkunci',False)and t.arah==logic.TRANSFER and t.jenis_kode=='TRANSFER'and t.cara_timbang=='DUA_KALI'and not t.jasa and all(getattr(t,k)is None for k in ['supplier_id','pelanggan_id','jasa_id','pengiriman_pk_id','pengiriman_snapshot','purchase_batch_id','pk_purchase_batch_id'])and route_supported(t.lintasan_transfer)and rule_supported(service.aturan_dari_snapshot(t)))
