"""Advisory presentation validation delegates to the authoritative Native rules.
No allocation, persistence, mutation or official result is produced here."""
from app.timbangan import service,logic

def periksa(raw):
    from app.timbangan.business.services.legacy_input import _angka,_karung
    errors={};warnings={};normalized={}
    for name in ('berat_kg','tara_per_karung_kg','berat_acuan_kg'):
        text=raw.get(name,'')
        if not text.strip():continue
        try:
            value=_angka(text)
            warning=logic.catatan_tera(value) if name == 'berat_kg' else None
            if warning:warnings[name]=warning
        except (service.LayananError,logic.ValidasiError) as exc:errors[name]=str(exc)
    if raw.get('jumlah_karung','').strip():
        try:service.periksa_jumlah_karung([service.InputMuatan(jenis_kode='',jumlah_karung=_karung(raw['jumlah_karung']))])
        except (service.LayananError,logic.ValidasiError) as exc:errors['jumlah_karung']=str(exc)
    if raw.get('nomor_polisi','').strip():
        try:normalized['nomor_polisi']=service._format_nopol(raw['nomor_polisi'])
        except service.LayananError as exc:errors['nomor_polisi']=str(exc)
    return dict(errors=errors,warnings=warnings,normalized=normalized)
