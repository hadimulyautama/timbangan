from types import SimpleNamespace
import pytest
from app.timbangan.partai_form.write import writer
@pytest.mark.parametrize('baseflag,batchflag,cap,process,claim,expected',[
 ('0','1',True,None,True,False),('1','0',True,None,True,False),('1','1',False,None,True,False),
 ('1','1',True,1,True,False),('1','1',True,None,False,False),('1','1',True,None,True,True)])
def test_batch_gate_requires_capability(monkeypatch,baseflag,batchflag,cap,process,claim,expected):
 monkeypatch.setenv('TERAFLOW_RUST_PARTAI_TAMBAH',baseflag);monkeypatch.setenv('TERAFLOW_RUST_PARTAI_BATCH_LANJUT',batchflag)
 monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41}if claim else {})
 monkeypatch.setattr(writer.rr,'_aktif',lambda:True);monkeypatch.setattr(writer.rr,'_KLIEN',object());monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic');monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=process));monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'partai_append_save_v1':True,'partai_existing_batch_v1':cap})
 assert writer.batch_available()is (expected or (baseflag=='0'and batchflag=='1'and cap and process is None and claim))
 if not cap and claim and baseflag=='1'and process is None:assert writer.runtime_available()
