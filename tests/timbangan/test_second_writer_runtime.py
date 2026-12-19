"""Read-only capability gate must not mistake an older/dead sidecar for a writer."""
from types import SimpleNamespace
import pytest
from app.timbangan.timbang_kedua.write import writer

@pytest.mark.parametrize('cap,flag,code,expected', [({},'1',None,False),({'second_regular_save_v1':True},'0',None,False),({'second_regular_save_v1':True},'1',1,False),({'second_regular_save_v1':True},'1',None,True)])
def test_runtime_gate(monkeypatch,cap,flag,code,expected):
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_KEDUA',flag)
    monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41,'ruang_id':'synthetic'})
    monkeypatch.setattr(writer.rr,'_aktif',lambda:True)
    monkeypatch.setattr(writer.rr,'_KLIEN',object())
    monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic')
    monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=code))
    monkeypatch.setattr(writer.rr,'_KEMAMPUAN',cap)
    assert writer.runtime_available()is expected

@pytest.mark.parametrize('draft_cap,draft_flag,expected',[(False,'1',False),(True,'0',False),(True,'1',True)])
def test_draft_gate_is_independent(monkeypatch,draft_cap,draft_flag,expected):
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_KEDUA','1')
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_SEMENTARA',draft_flag)
    monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41,'ruang_id':'synthetic'})
    monkeypatch.setattr(writer.rr,'_aktif',lambda:True)
    monkeypatch.setattr(writer.rr,'_KLIEN',object())
    monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic')
    monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=None))
    monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'second_regular_save_v1':True,'second_regular_draft_v1':draft_cap})
    assert writer.runtime_available('sementara')is expected
    assert writer.runtime_available('selesai')is True
    assert writer.runtime_available('unknown')is False

@pytest.mark.parametrize('jasa_cap,jasa_flag,expected',[(False,'1',False),(True,'0',False),(True,'1',True)])
def test_jasa_draft_gate_is_independent(monkeypatch,jasa_cap,jasa_flag,expected):
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_KEDUA','1')
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_SEMENTARA','0')
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA',jasa_flag)
    monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41,'ruang_id':'synthetic'})
    monkeypatch.setattr(writer.rr,'_aktif',lambda:True)
    monkeypatch.setattr(writer.rr,'_KLIEN',object())
    monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic')
    monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=None))
    monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'second_regular_save_v1':True,'second_regular_draft_v1':True,'second_jasa_draft_v1':jasa_cap})
    assert writer.runtime_available('sementara',jasa=True)is expected
    assert writer.runtime_available('sementara')is False
    assert writer.runtime_available('selesai')is True
    assert writer.runtime_available('selesai',jasa=True)is False

@pytest.mark.parametrize('cap,flag,expected',[(False,'1',False),(True,'0',False),(True,'1',True)])
def test_jasa_finish_gate_is_independent(monkeypatch,cap,flag,expected):
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_KEDUA_JASA',flag)
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_SEMENTARA_JASA','1')
    monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41,'ruang_id':'synthetic'})
    monkeypatch.setattr(writer.rr,'_aktif',lambda:True)
    monkeypatch.setattr(writer.rr,'_KLIEN',object())
    monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic')
    monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=None))
    monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'second_jasa_draft_v1':True,'second_jasa_save_v1':cap})
    assert writer.runtime_available('selesai',jasa=True)is expected
    assert writer.runtime_available('sementara',jasa=True)is True

@pytest.mark.parametrize('cap,flag,expected',[(False,'1',False),(True,'0',False),(True,'1',True)])
def test_bebas_draft_gate_is_independent(monkeypatch,cap,flag,expected):
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_SEMENTARA_BEBAS',flag)
    monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41,'ruang_id':'synthetic'})
    monkeypatch.setattr(writer.rr,'_aktif',lambda:True)
    monkeypatch.setattr(writer.rr,'_KLIEN',object())
    monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic')
    monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=None))
    monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'second_bebas_draft_v1':cap})
    assert writer.runtime_available('sementara',bebas=True)is expected
    assert writer.runtime_available('selesai',bebas=True)is False
    assert writer.runtime_available('sementara',bebas=True,jasa=True)is False

@pytest.mark.parametrize('cap,flag,expected',[(False,'1',False),(True,'0',False),(True,'1',True)])
def test_bebas_finish_gate_is_independent(monkeypatch,cap,flag,expected):
    monkeypatch.setenv('TERAFLOW_RUST_SIMPAN_KEDUA_BEBAS',flag)
    monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41,'ruang_id':'synthetic'})
    monkeypatch.setattr(writer.rr,'_aktif',lambda:True)
    monkeypatch.setattr(writer.rr,'_KLIEN',object())
    monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic')
    monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=None))
    monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'second_bebas_draft_v1':True,'second_bebas_save_v1':cap})
    assert writer.runtime_available('selesai',bebas=True)is expected
    assert writer.runtime_available('sementara',bebas=True)is True
    assert writer.runtime_available('selesai',bebas=True,jasa=True)is False
