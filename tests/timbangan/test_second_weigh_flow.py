"""Delta HTTP through the real Native entry point; all data is synthetic."""
import json,ast,copy
from datetime import timedelta
from pathlib import Path
import pytest
from sqlalchemy import select,func
from test_web import app_uji,klien,login
from app import database
from app.timbangan import service
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganMuatan,TimbanganKiriman
from app.timbangan.timbang_kedua.persistence.dao import decode,FIELDS,MUATAN
from app.timbangan.timbang_kedua.business import native_context,services
from starlette.requests import Request

async def ticket():
 async with database.SessionLocal() as db:
  a=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'))
  t=await service.simpan_timbang_pertama(db,akun=a,data=service.InputTimbang(kunci='second-ui-first',arah='MASUK',jenis_kode='GABAH_BASAH',supplier_id=1,berat_kg=15000,nomor_polisi='W 123 UJ',nama_sopir='Sopir Sintetis',muatan=[service.InputMuatan(jenis_kode='GABAH_BASAH',jumlah_karung=200,tara_per_karung_kg=0,berat_acuan_kg=9900,nomor_acuan='NOTA-UJI')]))
  t.timbang1_waktu-=timedelta(minutes=5);await db.commit();return t.id

async def test_actual_handler_form_preview_native_save_and_key_replay(klien,monkeypatch):
 tid=await ticket();await login(klien);path=f'/timbangan/tiket/{tid}';api=f'/timbangan/api/v1/timbang-kedua/{tid}'
 monkeypatch.setenv('TERAFLOW_REACT_TIMBANG_KEDUA','0');r=await klien.get(api);assert r.status_code==404
 old=await klien.get(path);assert 'data-fw-stage="second"' in old.text
 monkeypatch.setenv('TERAFLOW_REACT_TIMBANG_KEDUA','1')
 r=await klien.get(path+'?kembali=%2Ftimbangan%2Ftiket%3Fq%3DUJI');assert r.status_code==200 and r.headers['x-teraflow-frontend']=='react-timbang-kedua-v1'
 r=await klien.get(api+'?kembali=%2Ftimbangan%2Ftiket%3Fq%3DUJI');assert r.status_code==200,r.text;d=r.json();f=d['formulir'];assert f['values']['tara_per_karung_kg']=='0.0000';assert f['back_href']=='/timbangan/tiket?tab=truk&q=UJI&kegiatan=&batas=20&halaman=1';assert f['pihak']=='H. Anton';assert d['zona']=='Asia/Jakarta'
 assert 'data-fw-stage="second"' in (await klien.get(path+'?mode=native')).text
 raw={'berat_kg':'5.000','jumlah_karung':'200','tara_per_karung_kg':'0.250','berat_acuan_kg':'9900','nomor_acuan':'NOTA-UJI'}
 denied=await klien.post(path+'/pratinjau',data=raw,headers={'x-teraflow-scope':'other-tenant'});assert denied.status_code==409
 preview=await klien.post(path+'/pratinjau',data=raw,headers={'x-teraflow-scope':d['scope']});assert preview.status_code==200,preview.text;assert preview.json()['nilai']['Berat barang']=='9.950 kg'
 # The old client without scope retains its exact result; preview writes nothing.
 assert (await klien.post(path+'/pratinjau',data=raw)).json()==preview.json()
 async with database.SessionLocal() as db:
  t=await db.get(TimbanganTransaksi,tid);assert t.timbang2_kg is None;assert await db.scalar(select(func.count()).select_from(TimbanganKiriman))==0
 payload={**raw,'kunci':f['kunci'],'waktu':f['values']['waktu'],'aksi':'selesai','catatan':'Uji delta'};headers={'X-Timbangan-Kiriman':f['kunci'],'X-Timbangan-Akun':d['akun']}
 first=await klien.post(path,data=payload,headers=headers);assert first.status_code==200,first.text;receipt=first.json();assert receipt['tersimpan'] is True
 again=await klien.post(path,data=payload,headers=headers);assert again.status_code==200 and again.json()['tujuan']==receipt['tujuan']
 async with database.SessionLocal() as db:
  t=await db.get(TimbanganTransaksi,tid);assert t.status_tiket=='SELESAI';assert t.berat_barang_kg==9950;assert await db.scalar(select(func.count()).select_from(TimbanganTransaksi))==1;assert await db.scalar(select(func.count()).select_from(TimbanganKiriman))==1
 detail=await klien.get(receipt['tujuan']);assert detail.status_code==200

async def test_stored_projection_matches_native_zero_sampling_and_policy(klien,monkeypatch):
 tid=await ticket();await login(klien)
 async with database.SessionLocal() as db:
  b=await service.ambil_transaksi(db,tid);a=await db.scalar(select(TimbanganAkun).where(TimbanganAkun.username=='budi'));t=b.trx;m=t.muatan[0]
  req=Request({'type':'http','method':'GET','path':f'/timbangan/tiket/{tid}','headers':[],'query_string':b''})
  raw={k:getattr(t,k) for k in FIELDS}
  for k in ('timbang1_kg','timbang2_kg'):raw[k]=str(raw[k])if raw[k]is not None else None
  for k in ('timbang1_waktu','created_at'):raw[k]=raw[k].isoformat()if raw[k]is not None else None
  raw['pihak']=b.supplier_nama;row={k:getattr(m,k) for k in MUATAN}
  for k in ('tara_per_karung_kg','berat_acuan_kg'):row[k]=str(row[k])
  raw['muatan']=[row]
  state,projected=decode({'state':'form','ticket':raw},tid);assert state=='form'
  native=services.project(await native_context.build(req,a,db,b),'/timbangan/tiket');rust=services.project(await native_context.build(req,a,db,projected),'/timbangan/tiket')
  # Server clock and fresh per-opening request key are intentionally separate.
  for x in (native,rust):x.pop('kunci');x.pop('waktu_label');x['values'].pop('waktu')
  assert native==rust
  for mutate in [lambda x:x.update(id=tid+1),lambda x:x['muatan'][0].update(tara_per_karung_kg='NaN'),lambda x:x['muatan'].append(copy.deepcopy(row)),lambda x:x.update(jasa=True)]:
   bad=copy.deepcopy(raw);mutate(bad)
   with pytest.raises(ValueError):decode({'state':'form','ticket':bad},tid)
