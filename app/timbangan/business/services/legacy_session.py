"""Canonical server actor/scope helpers, not frontend authorization."""
import json,hashlib,hmac
from app.timbangan.security import NAMA_COOKIE,_kunci
from app.timbangan.antrean.business.services import Actor

def actor(akun):return Actor(akun.id,akun.nama,akun.role,akun.role_label,akun.is_admin)

def scope(request,actor):
    from hmu_identitas.ruang_data import klaim_sesi
    payload=json.dumps([actor.id,actor.role,request.cookies.get(NAMA_COOKIE,''),klaim_sesi()],sort_keys=True,separators=(',',':'))
    return hmac.new(_kunci(),payload.encode(),hashlib.sha256).hexdigest()
