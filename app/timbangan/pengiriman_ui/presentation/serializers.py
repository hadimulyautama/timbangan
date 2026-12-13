from app.timbangan import service,format as fmt
from app.timbangan.config import tsettings
from app.timbangan.web import ringkas_aturan

def project(model):
    result=dict(model['context']);raw=model['raw'];rule=raw['rule'];active=model['settings']
    result['formulir']=dict(jenis_kode=rule.kode,nama=rule.nama,arah=rule.arah,ringkasan=ringkas_aturan(rule),kode_perkiraan=raw['kode'],kunci=raw['kunci'],waktu=raw['waktu'].strftime('%Y-%m-%dT%H:%M'),kapasitas=fmt.kg(active.get('kapasitas_jembatan_kg',tsettings.kapasitas_jembatan_kg)),batas_teks=dict(nomor_polisi=service.BATAS_NOPOL,nama_sopir=service.BATAS_NAMA),kendaraan=raw['kendaraan'],sopir=raw['sopir'])
    return result
