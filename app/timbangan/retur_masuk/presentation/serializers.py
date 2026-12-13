from app.timbangan.barang_masuk.presentation.serializers import project as incoming

def project(model):
    if model['kind'] is None:model={**model,'raw':model['raw']['choices']}
    data=incoming(model)
    if model['kind'] is not None:
        data['formulir'].update(pihak_label='Supplier' if model['raw']['rule'].arah=='RETUR_KELUAR' else 'Pelanggan',pihak_field='supplier_id')
    return data
