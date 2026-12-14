"""Advisory uses the same backend parsers and location guard as Native Save."""
from app.timbangan.barang_masuk.business.services import periksa as common
from app.timbangan import lintasan_transfer
async def periksa(raw,*,db):
    result=common(raw)
    # Empty selections remain ordinary required controls, not a preview error.
    if raw.get('transfer_asal') and raw.get('transfer_tujuan'):
        try:await lintasan_transfer.baca(db,raw['transfer_asal'],raw['transfer_tujuan'])
        except lintasan_transfer.LintasanTidakSah as exc:result['errors']['transfer_tujuan']=str(exc)
    return result
