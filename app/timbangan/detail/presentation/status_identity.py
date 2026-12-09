"""Jembatan sesi Native yang sudah lolos butuh_akun; tidak membuat identitas baru."""
from ..business.status_pengiriman import IdentitasStatus

def dari_sesi(request,profil):
    from app.timbangan import security
    bersama=getattr(profil,'akun_id',None)
    if type(bersama) is not int or bersama<=0:return None
    data=security._token.baca_token(security._kunci(),request.cookies.get(security.NAMA_COOKIE))
    if not security.sesi_sah(data) or not data.get(security.TANDA_BERSAMA) or data.get('akun_id')!=bersama:return None
    identity=IdentitasStatus(bersama,data.get('versi'))
    return identity if identity.sah() else None
