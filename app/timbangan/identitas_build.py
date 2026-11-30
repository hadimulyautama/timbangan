"""Identitas image untuk health; tidak membaca tiket, akun, atau rahasia."""
import os,re
from pathlib import Path
from datetime import datetime,timezone
from hmu_identitas.ruang_data import RuangData

BERKAS=Path(__file__).resolve().parents[2]/'KOMIT'

def identitas():
    from app.timbangan.web import VERSI
    try:ruang=RuangData.lingkungan()
    except RuntimeError:ruang=None
    env=os.getenv('RAILWAY_GIT_COMMIT_SHA','').strip()
    try:berkas=BERKAS.read_text().strip()
    except OSError:berkas=''
    valid=lambda v:bool(re.fullmatch('[0-9a-f]{40}',v))
    commit=env if valid(env) else berkas if valid(berkas) else None
    if valid(env) and valid(berkas) and env!=berkas:commit=None
    return dict(health_schema=1,app='teraflow',company_id=ruang.company_id if ruang else None,
        checked_at=datetime.now(timezone.utc).isoformat(),build=dict(commit=commit,version=str(VERSI)))
