from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'rust_acuan'))
from common import *
from app.timbangan import master_baca as module
from app.timbangan.routes import pos
from datetime import datetime,timezone
from uuid import UUID
# Data volatil formulir disamakan untuk pembandingan HTML, bukan dipangkas.
pos.uuid4=lambda:UUID('00000000-0000-4000-8000-000000000001')
pos.sekarang=lambda:datetime(2026,12,8,12,0,tzinfo=timezone.utc)
service.sekarang=pos.sekarang
PATHS=['/timbangan/','/timbangan/pilih/MASUK','/timbangan/timbang/GABAH_KERING','/timbangan/jasa/GABAH_KERING','/timbangan/partai/GABAH_KERING/baru']
def receipt(name,data):
 (ROOT/'evidence'/name).write_text(json.dumps(data,indent=2,default=str))
def attrs(row):return {c.name:getattr(row,c.name) for c in row.__table__.columns}
