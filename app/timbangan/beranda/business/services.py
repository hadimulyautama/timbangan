"""Presentation model derived from the same authorized canonical Home reads.
No client-side eligibility, SQL, writes, provider calls or cross-request cache.
"""
from app.timbangan import format as fmt
from app.timbangan.models import TIKET_DITUTUP_PAKSA, TIKET_SELESAI
from app.timbangan.web import ARAH_LABEL, NADA_STATUS, ringkas_aturan
from app.timbangan.logic import STATUS_LABEL

PREFIX = '/timbangan'

def project(ctx):
    def card(key, name, description, directions, *, pattern='/timbang/', partai=False, choices=None):
        rows = choices if choices is not None else [j for a in directions for j in ctx['per_arah'].get(a, [])]
        options = []
        for j in rows:
            rule = ctx['peta'].get(j.kode)
            options.append(dict(label=j.nama, href=PREFIX+pattern+j.kode+('/baru' if partai else ''),
                                rule=ringkas_aturan(rule) if rule and not partai else ''))
        return dict(key=key, label=name, description=description, options=options) if options else None
    cards = [
        card('masuk', 'Barang masuk', 'Penerimaan barang · pilih komoditas', ['MASUK']),
        card('jasa', 'Barang masuk jasa', 'Titipan jasa giling · barang pelanggan', ['MASUK'], pattern='/jasa/', choices=ctx['jenis_jasa']),
        card('partai', 'Barang masuk — partai kecil', 'Ditimbang satu per satu, tetap satu kode', ['MASUK'], pattern='/partai/', partai=True),
        dict(key='pengiriman', label='Pengiriman', description='Muatan mengikuti Produksi · bisa beberapa komoditas dan kemasan',
             options=[dict(label='Pengiriman', href=PREFIX+'/timbang/PENGIRIMAN', rule='')]),
        card('transfer', 'Transfer internal', 'Pindah barang antar unit sendiri', ['TRANSFER']),
        card('retur', 'Retur', 'Dari pelanggan, atau ke supplier', ['RETUR_MASUK', 'RETUR_KELUAR']),
        card('bebas', 'Jasa timbang', 'Menimbang barang pihak lain', ['BEBAS']),
    ]
    def kg(value):
        return fmt.angka(value, 3).rstrip('0').rstrip(',')+' kg'
    def ticket(b, recent=False):
        t=b.trx
        activity='Barang masuk jasa · Titipan jasa giling' if t.jasa else ARAH_LABEL.get(t.arah,t.arah.lower())
        info=ctx['NAMA_JENIS'].get(t.jenis_kode,t.jenis_kode)+' · '+activity
        tags=[]
        if recent:
            if not t.selesai:tags.append(dict(label='Partai berjalan' if t.partai else 'Menunggu timbang kedua',tone='netral'))
            elif t.status_tiket==TIKET_DITUTUP_PAKSA:tags.append(dict(label='Ditutup paksa',tone='hati'))
            else:
                tags.append(dict(label='Timbang selesai',tone='netral'))
                tags.append(dict(label=STATUS_LABEL.get(t.status_kontrol,t.status_kontrol) if t.status_kontrol else 'Belum lengkap',tone=NADA_STATUS.get(t.status_kontrol,'netral')))
            info+=' · '+fmt.tgl(t.tanggal,True)+' · '+fmt.jam(t.timbang2_waktu or t.timbang1_waktu)
            weight=(kg(t.timbang1_kg or 0)+' sementara' if t.partai else 'Berat barang belum tersedia') if not t.selesai else kg(t.berat_barang_kg) if t.berat_barang_kg is not None else 'Berat barang belum tersedia'
            return dict(id=t.id, href=PREFIX+'/transaksi/'+str(t.id), title=t.nomor_polisi or t.kode, party=b.pihak_tampil,
                        tags=tags, lines=[info], code=t.kode, emphasis=weight, action='Detail & cetak' if t.status_tiket==TIKET_SELESAI else 'Detail')
        tags.append(dict(label='Partai' if t.partai else 'Lama' if t.id in ctx['menganggur'] else 'Tahap 2',tone='hati' if not t.partai and t.id in ctx['menganggur'] else 'netral'))
        lines=[info]
        if t.partai:lines.append(str(len(t.penimbangan))+' kali timbang · '+kg(t.timbang1_kg or 0)+' sementara')
        lines.append('Timbang pertama · sejak '+fmt.tgl_jam(t.timbang1_waktu or t.timbang1_waktu_sistem or t.created_at))
        return dict(id=t.id, href=PREFIX+('/partai/' if t.partai else '/tiket/')+str(t.id), title=t.kode if t.partai else t.nomor_polisi or t.kode,
                    party=b.pihak_tampil,tags=tags,lines=lines,code=t.kode+(' · Belum ditutup' if t.partai else ''),emphasis='',action='Lanjutkan partai' if t.partai else 'Timbang kedua')
    return dict(hari=fmt.tgl(ctx['hari_lokal']),cards=[c for c in cards if c],counts=ctx['jumlah_antrean'],
                waiting={k:[ticket(b) for b in ctx['kelompok'][k]] for k in ('truk','partai')},recent=[ticket(b,True) for b in ctx['hari_ini_daftar']])
