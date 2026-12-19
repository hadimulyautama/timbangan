from types import SimpleNamespace
import pytest
from app.timbangan.partai_form.write import create as writer
@pytest.mark.parametrize('baseflag,externalflag,cap,process,claim,expected',[
 ('0','1',True,None,True,False),('1','0',True,None,True,False),('1','1',False,None,True,False),
 ('1','1',True,1,True,False),('1','1',True,None,False,False),('1','1',True,None,True,True)])
def test_external_gate_requires_capability(monkeypatch,baseflag,externalflag,cap,process,claim,expected):
 monkeypatch.setenv('TERAFLOW_RUST_PARTAI_BUAT',baseflag);monkeypatch.setenv('TERAFLOW_RUST_PARTAI_BUAT_EKSTERNAL',externalflag)
 monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41}if claim else {})
 monkeypatch.setattr(writer.rr,'_aktif',lambda:True);monkeypatch.setattr(writer.rr,'_KLIEN',object());monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic');monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=process));monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'partai_create_save_v1':True,'partai_create_regular_v2':True,'partai_create_external_v1':cap})
 assert writer.external_available()is expected
 if not cap and claim and baseflag=='1'and process is None:assert writer.runtime_available()and writer.variants_available()

@pytest.mark.parametrize('kind,ok', [('MENIR_MASUK',True),('BEKATUL_MASUK',True),('REJECT_MASUK',True),('HS_0123456789ABCDE_MASUK',True),('MENIR',False),('HS_0123456789ABCDE',False),('PENGIRIMAN',False),('HS_short_MASUK',False),('HS_0123456789abcde_MASUK',False)])
def test_external_namespace_is_incoming_only(kind,ok):
 assert writer.external_kind(kind)is ok
