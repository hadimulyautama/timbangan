from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'rust_acuan'))
from common import *
from app.timbangan.detail.persistence import dao
API='/timbangan/api/v1/detail'
def receipt(name,data):(ROOT/'evidence'/name).write_text(json.dumps(data,indent=2,default=str))
