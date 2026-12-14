"""Only authorized display fields; no hidden integration metadata or stock state."""
from app.timbangan.barang_masuk.presentation.serializers import project as common
from app.timbangan import logic,service
def project(model):
    if model['kind'] is None:model={**model,'raw':model['raw']['choices']}
    data=common(model)
    if model['kind'] is not None:
        locations=model['raw']['locations']
        data['formulir']['transfer']={**locations,'nopol_wajib':logic.TRANSFER in service.ARAH_WAJIB_NOPOL,'tidak_lengkap':not locations['asal'] or not locations['tujuan']}
    return data
