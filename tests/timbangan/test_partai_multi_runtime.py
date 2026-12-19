from types import SimpleNamespace
import pytest
from app.timbangan.partai_form.write import create as writer
@pytest.mark.parametrize('baseflag,multiflag,cap,process,claim,expected',[
 ('0','1',True,None,True,False),('1','0',True,None,True,False),('1','1',False,None,True,False),
 ('1','1',True,1,True,False),('1','1',True,None,False,False),('1','1',True,None,True,True)])
def test_multi_gate_requires_explicit_capability_and_preserves_single(monkeypatch,baseflag,multiflag,cap,process,claim,expected):
 monkeypatch.setenv('TERAFLOW_RUST_PARTAI_BUAT',baseflag);monkeypatch.setenv('TERAFLOW_RUST_PARTAI_BUAT_MULTI',multiflag)
 monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41}if claim else {})
 monkeypatch.setattr(writer.rr,'_aktif',lambda:True);monkeypatch.setattr(writer.rr,'_KLIEN',object());monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic');monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=process));monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'partai_create_save_v1':True,'partai_create_regular_v2':True,'partai_create_multi_v1':cap})
 assert writer.multi_available()is expected
 if not cap and claim and baseflag=='1'and process is None:assert writer.runtime_available()and writer.variants_available()
