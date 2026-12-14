from urllib.parse import urlencode
from datetime import datetime
from app.timbangan import format as fmt,logic

def project(model):
    data=dict(model['context'])
    if model.get('target'):return dict(data,redirect=model['target'])
    raw=model['raw'];rule=model['rule'];t=raw.get('ticket');ident=model['ident'];back=model['back']
    form=dict(jenis_kode=rule.kode,nama=rule.nama,kunci=model['kunci'],pihak_label=logic.PIHAK_LABEL.get(rule.arah,'Pihak'),
        pihak=raw.get('pihak',[]),action='/timbangan/partai/'+(str(ident) if ident else rule.kode+'/baru'),
        back_href=back,ticket=None)
    if t:
        form['ticket']=dict(id=t['id'],kode=t['kode'],pihak=t['pihak'],total=fmt.angka_rinci(t['total']),
            jumlah_karung=t['jumlah_karung'],detail_href='/timbangan/transaksi/'+str(ident)+'?'+urlencode({'kembali':back}),
            langkah=[dict(urutan=p['urutan'],berat=fmt.angka_rinci(p['berat_kg']),waktu=fmt.jam(datetime.fromisoformat(p['waktu']) if p['waktu'] else None),
                hapus_action='/timbangan/partai/'+str(ident)+'/hapus' if len(t['langkah'])>1 else None) for p in t['langkah']])
    return dict(data,formulir=form)
