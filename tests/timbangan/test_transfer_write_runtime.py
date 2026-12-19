import json
from types import SimpleNamespace as N
import pytest
from app.timbangan import logic
from app.timbangan.transfer_ui.write import first as F,policy
from app.timbangan.timbang_kedua.write import writer as W

@pytest.mark.parametrize('missing,flag,dead,expected',[(None,'1',False,(True,True,True)),('first_transfer_manual_v1','1',False,(False,True,True)),('second_transfer_manual_draft_v1','1',False,(True,False,True)),('second_transfer_manual_save_v1','1',False,(True,True,False)),(None,'0',False,(False,False,False)),(None,'1',True,(False,False,False))])
def test_three_manual_stages_have_explicit_capabilities(monkeypatch,missing,flag,dead,expected):
 caps={k:True for k in ['first_transfer_manual_v1','second_transfer_manual_draft_v1','second_transfer_manual_save_v1']}
 if missing:caps.pop(missing)
 monkeypatch.setenv(F.FLAG,flag);monkeypatch.setattr(F,'klaim_sesi',lambda:{'company_id':41});monkeypatch.setattr(W,'klaim_sesi',lambda:{'company_id':41});monkeypatch.setattr(W.rr,'_aktif',lambda:True);monkeypatch.setattr(W.rr,'_KLIEN',object());monkeypatch.setattr(W.rr,'_KUNCI',b'synthetic');monkeypatch.setattr(W.rr,'_PROSES',N(returncode=1 if dead else None));monkeypatch.setattr(W.rr,'_KEMAMPUAN',caps)
 assert(F.runtime_available(),W.runtime_available('sementara',transfer=True),W.runtime_available('selesai',transfer=True))==expected
 assert W.runtime_available(transfer=True,jasa=True)is False and W.runtime_available(transfer=True,bebas=True)is False

def ticket():
 return N(arah='TRANSFER',jenis_kode='TRANSFER',cara_timbang='DUA_KALI',jasa=False,terkunci=False,supplier_id=None,pelanggan_id=None,jasa_id=None,pengiriman_pk_id=None,pengiriman_snapshot=None,purchase_batch_id=None,pk_purchase_batch_id=None,timbang1_kg=15000,muatan=[N(jenis_kode='TRANSFER')],aturan_snapshot=json.dumps(logic.JENIS_PETA['TRANSFER'].__dict__),lintasan_transfer={'versi':1,'asal':{'gudang_id':1,'nama':'G1 sintetis'},'tujuan':{'gudang_id':2,'silo_id':None,'pilihan':'gudang:2','nama':'G2 sintetis'}})

def test_manual_ticket_and_silo_route():
 t=ticket();assert policy.ticket_supported(t)
 t.lintasan_transfer['tujuan'].update(silo_id=3,pilihan='silo:3');assert policy.ticket_supported(t)

@pytest.mark.parametrize('field,value',[('pengiriman_pk_id',1),('pengiriman_snapshot',{}),('supplier_id',1),('pelanggan_id',1),('jasa_id',1),('jasa',True),('arah','KELUAR'),('terkunci',True),('timbang1_kg',None),('timbang1_kg',float('nan')),('muatan',[]),('purchase_batch_id',1)])
def test_linked_or_unsupported_ticket_keeps_native(field,value):
 t=ticket();setattr(t,field,value);assert not policy.ticket_supported(t)

@pytest.mark.parametrize('change',[lambda t:t.lintasan_transfer.update(_pengiriman_pk={'id':1}),lambda t:t.lintasan_transfer.update(versi=True),lambda t:t.lintasan_transfer['tujuan'].update(pilihan='bebas'),lambda t:t.lintasan_transfer['tujuan'].update(gudang_id=1),lambda t:t.lintasan_transfer['asal'].update(nama=1)])
def test_legacy_or_pk_route_is_not_manual(change):
 t=ticket();change(t);assert not policy.ticket_supported(t)
