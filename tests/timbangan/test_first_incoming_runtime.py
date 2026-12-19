from types import SimpleNamespace
import pytest
from app.timbangan.barang_masuk.write import first as writer
@pytest.mark.parametrize('cap,flag,code,expected',[(False,'1',None,False),(True,'0',None,False),(True,'1',1,False),(True,'1',None,True)])
def test_first_incoming_has_independent_gate(monkeypatch,cap,flag,code,expected):
 monkeypatch.setenv('TERAFLOW_RUST_TIMBANG_PERTAMA_MASUK',flag)
 monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41})
 monkeypatch.setattr(writer.rr,'_aktif',lambda:True)
 monkeypatch.setattr(writer.rr,'_KLIEN',object())
 monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic')
 monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=code))
 monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'first_regular_incoming_v1':cap,'second_bebas_save_v1':True})
 assert writer.runtime_available()is expected
