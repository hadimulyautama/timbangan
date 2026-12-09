from copy import deepcopy
from pathlib import Path
import json
import pytest
from app.timbangan.detail.persistence import pengiriman_dao as D

RAW=json.loads((Path(__file__).resolve().parents[1]/'fixtures/detail_pengiriman_rpc.json').read_text())

def test_actual_rust_dto_allowlist_decimal_identity_and_trace():
    decoded=D.decode(deepcopy(RAW),1);t=decoded['ticket'];p=t['pengiriman']
    assert t['berat_barang_kg']=='4000.000'
    assert [g['pelanggan_id'] for g in p['kelompok']]==[71,72]
    assert [g['subtotal'] for g in p['kelompok']]==['1500','2500']
    assert '_snapshot' not in json.dumps(decoded)
    assert p['tara_baris'][0]=={'urutan':1,'total':'2.0000'}
    assert D.sumber_cocok()

@pytest.mark.parametrize('damage',['weight','owner','subtotal','total','tare','print','text','extra','void','wrong-ticket'])
def test_corrupt_or_out_of_scope_dto_is_rejected(damage):
    raw=deepcopy(RAW);t=raw['ticket'];p=t['pengiriman']
    if damage=='weight':p['kelompok'][0]['baris'][0]['berat_kg']='499.999'
    if damage=='owner':p['kelompok'][0]['pelanggan_id']=72
    if damage=='subtotal':p['kelompok'][0]['subtotal']='NaN'
    if damage=='total':p['total_acuan']='3999.99'
    if damage=='tare':p['tara_baris'][0]['total']='2.01'
    if damage=='print':p['petugas_cetak']=[{'urutan':1,'nama':'invented'}]
    if damage=='text':p['perangkat_kode']={'data':'untrusted'}
    if damage=='extra':p['kelompok'][0]['baris'][0]['harga']=999
    if damage=='void':t['status_transaksi']='VOID'
    if damage=='wrong-ticket':t['id']=2
    with pytest.raises((ValueError,TypeError,KeyError)):D.decode(raw,1)

@pytest.mark.asyncio
async def test_feature_off_and_source_mismatch_return_whole_native(monkeypatch):
    monkeypatch.setenv('TERAFLOW_REACT_DETAIL_PENGIRIMAN','0')
    assert await D.baca(1,None)==({'state':'native','ticket':None},'native')
    monkeypatch.setenv('TERAFLOW_REACT_DETAIL_PENGIRIMAN','1')
    monkeypatch.setattr(D,'sumber_cocok',lambda:False)
    assert await D.baca(1,None)==({'state':'native','ticket':None},'native')

@pytest.mark.parametrize('field,bad',[('nama',{'bad':'shape'}),('nama',123),('satuan',{'kg':1}),('kode_perintah',{'id':11}),('kualitas_id',True),('merek_produk_id','4'),('packaging_material_id',-1),('package_size_id',[])])
def test_stored_optional_fields_must_still_match_the_public_contract(field,bad):
    raw=deepcopy(RAW)
    raw['ticket']['pengiriman']['_snapshot']['muatan'][0][field]=bad
    raw['ticket']['pengiriman']['kelompok'][0]['baris'][0][field]=bad
    with pytest.raises((ValueError,TypeError,KeyError)):D.decode(raw,1)
