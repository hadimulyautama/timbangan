"""Legacy PadiFlow QC must not cross TeraFlow presentation boundary."""
from copy import deepcopy
from datetime import datetime
import pytest
from app.timbangan.rincian_masuk import proyeksi_penerimaan

@pytest.mark.parametrize('legacy_qc', [None, [], [{'status':'QC-RAHASIA','putaran':[{'waktu':'not-a-date','hasil':[['Nilai QC','QC-NILAI']]}]}], {'malformed':'also ignored'}])
def test_qc_legacy_diabaikan_tanpa_menghilangkan_penerimaan(legacy_qc):
    data = dict(tiket_id=7,kode_tiket='UJI-7',jenis_kode='GABAH_BASAH',jasa=False,status='tercatat',cakupan='Gudang 1',berat_diterima_kg='9980.84',keterangan_berat='Bobot tercatat',pesanan={'id':3,'kode':'JAS-3','qc':legacy_qc},qc=legacy_qc,catatan=[dict(id=1,model='gabah',kode='TERIMA-1',pemilik='Pabrik',jasa_id=None,jasa_kode=None,berat_kg='9980.84',status='diproses',sementara=False,waktu='2026-12-20T03:00:00+00:00',petugas='Petugas penerimaan',lokasi=['Gudang 1'],qc=legacy_qc,mutu='QC-NILAI',putaran=legacy_qc)])
    before=deepcopy(data);out=proyeksi_penerimaan(data)
    assert data==before
    assert out['berat_diterima_kg']=='9980.84' and out['status']=='tercatat'
    assert out['pesanan']=={'id':3,'kode':'JAS-3'}
    c=out['catatan'][0]
    assert c['lokasi']==['Gudang 1'] and c['petugas']=='Petugas penerimaan' and c['status']=='diproses'
    assert isinstance(c['waktu'],datetime)
    assert not any(k in out or k in c for k in ('qc','putaran','mutu'))
    assert 'QC-RAHASIA' not in str(out) and 'QC-NILAI' not in str(out)
