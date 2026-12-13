"""Server-owned form policy; frontend renders it and posts to Native."""
from app.timbangan.barang_masuk.presentation.serializers import project as common
from app.timbangan import service,logic
from app.timbangan.models import CARA_DUA_KALI,CARA_SEKALI
def project(model):
    if model['kind'] is None:model={**model,'raw':model['raw']['choices']}
    data=common(model)
    if model['kind'] is not None:
        data['formulir'].update(pihak_label=logic.PIHAK_LABEL[logic.BEBAS],pihak_field='supplier_id',bebas={
            'nopol_wajib':logic.BEBAS in service.ARAH_WAJIB_NOPOL,
            'cara_awal':CARA_DUA_KALI,
            'cara_pilihan':[
                {'nilai':CARA_DUA_KALI,'judul':'Dua kali','bantu':'Bermuatan lalu kosong — netto dihitung sendiri.','jumlah_karung_wajib':False},
                {'nilai':CARA_SEKALI,'judul':'Sekali saja','bantu':'Langsung selesai. Tidak ada pembanding.','jumlah_karung_wajib':not service.samping_curah(model['raw']['rule'])}],
            'tinjauan':'Dua kali: tiket tetap terbuka untuk timbang kedua. Sekali saja: langsung diselesaikan oleh server.',
            'panduan_timbang':'Dua kali: bermuatan lalu kosong. Sekali saja: langsung selesai, tanpa pembanding.'})
    return data
