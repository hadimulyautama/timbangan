"""HTTP display serialization only. Business reads and writes stay server-side."""
from app.timbangan import service,format as fmt
from app.timbangan.config import tsettings
from app.timbangan.web import ringkas_aturan

def project(model):
    data=dict(model['context']);raw=model['raw'];kind=model['kind'];active=model['settings']
    if kind is None:
        data['pilihan'] = [dict(kode=p['kode'],nama=p['nama'],ringkasan=ringkas_aturan(p['rule']) if p['rule'] else '') for p in raw]
    else:
        rule=raw['rule']
        data['formulir'] = dict(jenis_kode=rule.kode,nama=rule.nama,arah=rule.arah,
            ringkasan=ringkas_aturan(rule),kode_perkiraan=raw['kode'],kunci=raw['kunci'],
            waktu=raw['waktu'].strftime('%Y-%m-%dT%H:%M'),
            tara_isian=('%.4f' % raw['tara']) if raw['tara'] else '',
            muatan_curah=service.samping_curah(rule),
            kapasitas=fmt.kg(active.get('kapasitas_jembatan_kg',tsettings.kapasitas_jembatan_kg)),
            batas_teks=dict(nomor_polisi=service.BATAS_NOPOL,nama_sopir=service.BATAS_NAMA),
            pihak=[dict(id=str(row['id']),nama=row['nama_supplier'],kelompok=group)
                   for rows,group in ((raw['frequent'],'Sering datang'),(raw['others'],'Lainnya')) for row in rows],
            kendaraan=[dict(nomor_polisi=row['nomor_polisi'],sopir_terakhir=row['sopir_terakhir']) for row in raw['kendaraan']],
            sopir=[dict(nama=row['nama'],alias=row['alias']) for row in raw['sopir']])
    return data
