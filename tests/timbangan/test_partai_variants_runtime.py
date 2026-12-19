from types import SimpleNamespace
import pytest
from app.timbangan.partai_form.write import create as writer
@pytest.mark.parametrize('baseflag,variantflag,cap,process,claim,expected',[
 ('0','1',True,None,True,False),('1','0',True,None,True,False),('1','1',False,None,True,False),
 ('1','1',True,1,True,False),('1','1',True,None,False,False),('1','1',True,None,True,True)])
def test_variant_gate_preserves_old_writer_and_requires_new_capability(monkeypatch,baseflag,variantflag,cap,process,claim,expected):
 monkeypatch.setenv('TERAFLOW_RUST_PARTAI_BUAT',baseflag);monkeypatch.setenv('TERAFLOW_RUST_PARTAI_BUAT_VARIAN',variantflag)
 monkeypatch.setattr(writer,'klaim_sesi',lambda:{'company_id':41}if claim else {})
 monkeypatch.setattr(writer.rr,'_aktif',lambda:True);monkeypatch.setattr(writer.rr,'_KLIEN',object());monkeypatch.setattr(writer.rr,'_KUNCI',b'synthetic');monkeypatch.setattr(writer.rr,'_PROSES',SimpleNamespace(returncode=process));monkeypatch.setattr(writer.rr,'_KEMAMPUAN',{'partai_create_save_v1':True,'partai_create_regular_v2':cap})
 assert writer.variants_available()is expected
 if not cap and claim and baseflag=='1'and process is None:assert writer.runtime_available()

@pytest.mark.asyncio
@pytest.mark.parametrize('kind',['HS_0123456789ABCDE_MASUK','MENIR_MASUK','BEKATUL_MASUK','REJECT_MASUK','PENGIRIMAN','TRANSFER','BEBAS'])
async def test_external_or_other_paths_leave_before_database_or_dispatch(kind):
 async def form():return {}
 request=SimpleNamespace(form=form)
 assert await writer.attempt({'request':request,'db':None,'akun':None,'jenis_kode':kind}) is None
