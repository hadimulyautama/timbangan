import os
from urllib.parse import urlencode
from app.timbangan import service,format as fmt
from app.timbangan.web import PREFIX,ringkas_aturan

def transfer_ui_enabled():return os.getenv('TERAFLOW_REACT_TIMBANG_KEDUA_TRANSFER','1')=='1'
def manual_transfer(t):
    if not transfer_ui_enabled():return False
    from app.timbangan.transfer_ui.write.policy import ticket_supported
    return ticket_supported(t)
def return_ui_enabled():return os.getenv('TERAFLOW_REACT_TIMBANG_KEDUA_RETUR','1')=='1'
def manual_return(t):
    if not return_ui_enabled():return False
    from app.timbangan.retur_masuk.write import policy,policy_outgoing
    return policy.ticket_supported(t) if t.arah=='RETUR_MASUK' else policy_outgoing.ticket_supported(t) if t.arah=='RETUR_KELUAR' else False
async def supported_context(db,t):
    if not supported(t):return False
    if t.arah in ('TRANSFER','RETUR_MASUK','RETUR_KELUAR'):
        if db.bind.dialect.name!='postgresql':return False
        from app.timbangan.barang_masuk.write.native_plain import _linked
        return not await _linked(db,t.id)
    return True

def supported(t):
    inbound=(t.arah=='MASUK' and (not t.jasa or (
        os.getenv('TERAFLOW_REACT_TIMBANG_KEDUA_JASA','0')=='1'
        and t.pelanggan_id is not None and t.supplier_id is None)))
    bebas=(t.arah=='BEBAS' and t.jenis_kode=='BEBAS' and not t.jasa
        and t.supplier_id is None
        and os.getenv('TERAFLOW_REACT_TIMBANG_KEDUA_BEBAS','0')=='1')
    return ((inbound or bebas or manual_transfer(t) or manual_return(t)) and t.cara_timbang=='DUA_KALI'
            and t.status_tiket=='TERBUKA' and t.status_transaksi=='AKTIF'
            and t.pengiriman_pk_id is None and t.pengiriman_snapshot is None and(t.lintasan_transfer is None or t.arah=='TRANSFER'))

def input_number(v):
    if v is None:return ''
    s=str(v)
    return (s.rstrip('0').rstrip('.') if '.' in s else s).replace('.',',')

def project(ctx,back):
    t=ctx['b'].trx;m=t.muatan[0] if t.muatan else None;rule=ctx['aturan']
    curah=service.samping_curah(rule)
    data=dict(id=t.id,kode=t.kode,nama=rule.nama,pihak=ctx['b'].pihak_tampil,jasa=bool(t.jasa),arah=t.arah,
        nomor_polisi=t.nomor_polisi or t.kode,nama_sopir=t.nama_sopir or '—',
        first_weight=fmt.kg(t.timbang1_kg),first_time=fmt.tgl_jam(t.timbang1_waktu),
        action=f'{PREFIX}/tiket/{t.id}',preview=f'{PREFIX}/tiket/{t.id}/pratinjau',
        kunci=ctx['kunci'],back_href=back,guide=ringkas_aturan(rule),curah=curah,
        tara_hint=(f"Nilai tersimpan · sampling historis #{ctx['asal_tara_id']}" if ctx['asal_tara_id'] else 'Nilai tara tersimpan pada tiket' if m else 'Tara umum aturan komoditas'),
        waktu_label=ctx['sekarang'].strftime('%d/%m/%Y %H:%M'),
        values=dict(berat_kg=input_number(t.timbang2_kg),waktu=ctx['sekarang'].strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3],
            jumlah_karung=str(m.jumlah_karung) if m and m.jumlah_karung else '',tara_per_karung_kg='%.4f'%ctx['tara'],
            berat_acuan_kg=str(round(m.berat_acuan_kg)) if m and m.berat_acuan_kg else '',nomor_acuan=m.nomor_acuan or '' if m else '',catatan=t.catatan or ''),
        koreksi_href=f'{PREFIX}/transaksi/{t.id}/koreksi' if ctx['boleh_koreksi'] else None,
        batal_action=f'{PREFIX}/transaksi/{t.id}/batal',tutup_action=f'{PREFIX}/tiket/{t.id}/tutup')

    if t.arah=='TRANSFER':
        data['transfer']=dict(asal=t.lintasan_transfer['asal']['nama'],tujuan=t.lintasan_transfer['tujuan']['nama'])
    return data
