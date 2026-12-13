"""Advisory delegates to existing server parsers; never an official result."""
from app.timbangan.barang_masuk.business.services import periksa as common
from app.timbangan import service,logic
from app.timbangan.models import CARA_DUA_KALI,CARA_SEKALI
def periksa(raw,*,aturan):
    result=common(raw)
    from app.timbangan.business.services.legacy_input import _angka,_karung
    try:
        if raw.get('tara_lain_kg','').strip():_angka(raw['tara_lain_kg'])
    except (service.LayananError,logic.ValidasiError) as exc:result['errors']['tara_lain_kg']=str(exc)
    if raw.get('cara_timbang',CARA_DUA_KALI) not in (CARA_DUA_KALI,CARA_SEKALI):
        result['errors']['cara_timbang']='Cara timbang tidak dikenal.'
    elif raw.get('cara_timbang')==CARA_SEKALI:
        try:service.periksa_jumlah_karung([service.InputMuatan(jenis_kode=aturan.kode,jumlah_karung=_karung(raw.get('jumlah_karung','')))],wajib=not service.samping_curah(aturan))
        except (service.LayananError,logic.ValidasiError) as exc:result['errors']['jumlah_karung']=str(exc)
    return result
