from types import SimpleNamespace
import pytest
from app.timbangan.barang_masuk.write import first as writer
@pytest.mark.parametrize('base_flag,external_flag,base_cap,external_cap,code,expected',[
 ('1','1',True,True,None,True),('0','1',True,True,None,False),('1','0',True,True,None,False),('1','1',False,True,None,False),('1','1',True,False,None,False),('1','1',True,True,1,False)])
def test_external_requires_base_and_its_own_gate(monkeypatch,base_flag,external_flag,base_cap,external_cap,code,expected):
 monkeypatch.setenv(writer.FLAG,base_flag);monkeypatch.setenv('TERAFLOW_RUST_TIMBANG_PERTAMA_HASIL_SAMPING',external_flag)
 monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41});monkeypatch.setattr(writer.rr,'_aktif',lambda:True);monkeypatch.setattr(writer.rr,'_KLIEN',object());monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic');monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=code));monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'first_regular_incoming_v1':base_cap,'first_regular_external_v1':external_cap})
 assert writer.external_available()is expected
@pytest.mark.parametrize('kind,expected',[('MENIR_MASUK',True),('BEKATUL_MASUK',True),('REJECT_MASUK',True),('HS_0123456789ABCDE_MASUK',True),('HS_FEDCBA987654321_MASUK',True),('HS_0123456789abcde_MASUK',False),('HS_G123456789ABCDE_MASUK',False),('HS_123_MASUK',False),('MENIR',False),('PENGIRIMAN',False)])
def test_external_kind_scope(kind,expected):assert writer.external_kind(kind)is expected
