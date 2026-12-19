"""New-vehicle capability only; no master is written while preparing a plan."""
import os
from app.timbangan import riwayat_rust as rr
KINDS={'GABAH_BASAH','GABAH_KERING','BERAS_PK','BROKEN_MASUK','BERAS_MASUK','BEBAS','TRANSFER','RETUR_PELANGGAN','RETUR_SUPPLIER'}
FLAG='TERAFLOW_RUST_FIRST_NEW_VEHICLE'
def available():
 return (os.getenv(FLAG,'1')=='1'and rr._aktif()and rr._KLIEN is not None and rr._KUNCI is not None and rr._PROSES is not None and rr._PROSES.returncode is None and isinstance(rr._KEMAMPUAN,dict)and rr._KEMAMPUAN.get('first_new_vehicle_v1')is True)
def supported(kind,plate,*,allow_external=False):
 from app.timbangan.barang_masuk.write.first import external_kind
 return (kind in KINDS or allow_external and external_kind(kind))and bool(plate)and available()
