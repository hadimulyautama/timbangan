import json,unittest
from datetime import datetime
from types import SimpleNamespace as N
from unittest.mock import AsyncMock,patch
from app.timbangan import logic
from app.timbangan.partai_form.persistence import dao,rust_reader
from app.timbangan.partai_form.business import use_cases
from app.timbangan.partai_form.presentation import serializers
from app.timbangan.antrean.business.services import SesiBerubah

def ticket():
 return dict(id=3,kode='MSK-SYNTHETIC',jenis_kode='GABAH_KERING',status_tiket='TERBUKA',
 aturan_snapshot=json.dumps(dict(kode='GABAH_KERING',nama='Nama tersimpan',arah='MASUK')),
 pihak='Pemasok tersimpan',total='12.595',jumlah_karung='2',
 langkah=[dict(urutan=1,berat_kg='12.345',waktu='2026-12-14T08:00:00'),dict(urutan=2,berat_kg='0.250',waktu='2026-12-14T08:01:00')])
class PartaiUI(unittest.IsolatedAsyncioTestCase):
 async def test_real_http_json_session_for_new_routes_and_existing_html_redirect(self):
  from fastapi import FastAPI
  import httpx
  from app.timbangan.web import pasang
  from app.timbangan.db import get_db
  from app.timbangan.routes import _muat_setelan
  app=FastAPI();pasang(app)
  async def empty():yield None
  async def settings():return None
  app.dependency_overrides[get_db]=empty;app.dependency_overrides[_muat_setelan]=settings
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic')as c:
   for path in ['/timbangan/api/v1/partai-form/baru/GABAH_KERING','/timbangan/api/v1/partai-form/lanjut/3']:
    r=await c.get(path);self.assertEqual(r.status_code,401);self.assertIn('application/json',r.headers['content-type'])
   self.assertIn((await c.get('/timbangan/partai/GABAH_KERING/baru')).status_code,(302,303,307))
 async def test_new_choices_use_canonical_contact_ids_and_only_MASUK(self):
  rule=logic.JENIS_PETA['GABAH_KERING']
  with patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:rule))),patch.object(dao.service,'pihak_pilihan',AsyncMock(return_value=([N(id=8,nama_supplier='Nama sama')],[N(id=9,nama_supplier='Nama sama')]))):
   raw,label=await dao.formulir(None,N(),'GABAH_KERING')
  self.assertEqual([x['id']for x in raw['pihak']],['8','9']);self.assertEqual(label,'laravel-rust-master/native-policy')
  with patch.object(dao.master_baca,'baca',AsyncMock(return_value=N(aturan=lambda k:logic.JENIS_PETA['BEBAS']))),patch.object(dao.service,'pihak_pilihan',AsyncMock())as contact:
   with self.assertRaises(dao.service.LayananError):await dao.formulir(None,N(),'BEBAS')
   contact.assert_not_awaited()
 def test_stored_weight_strings_history_and_hapus_policy_are_server_projected(self):
  t=ticket();raw=dict(state='partai',ticket=t)
  rust_reader.codec(raw,3)
  model=dict(context={},raw=raw,rule=logic.JENIS_PETA['GABAH_KERING'],kunci='same-request',back='/timbangan/tiket?tab=partai',ident=3)
  f=serializers.project(model)['formulir']
  self.assertEqual(f['ticket']['total'],'12,595');self.assertEqual([p['berat']for p in f['ticket']['langkah']],['12,345','0,25'])
  self.assertEqual(f['action'],'/timbangan/partai/3');self.assertTrue(all(p['hapus_action']=='/timbangan/partai/3/hapus'for p in f['ticket']['langkah']))
  t['langkah']=t['langkah'][:1];self.assertIsNone(serializers.project(model)['formulir']['ticket']['langkah'][0]['hapus_action'])
 def test_codec_rejects_wrong_identity_order_nonfinite_or_extra_data(self):
  for change in [lambda t:t.update(id=8),lambda t:t.update(total='NaN'),lambda t:t.update(price='secret'),lambda t:t['langkah'][1].update(urutan=1)]:
   t=ticket();change(t)
   with self.assertRaises(ValueError):rust_reader.codec(dict(state='partai',ticket=t),3)
  for state in ['native','missing']:
   self.assertEqual(rust_reader.codec(dict(state=state,ticket=None),3)['state'],state)
   with self.assertRaises(ValueError):rust_reader.codec(dict(state=state,ticket=ticket()),3)
 async def test_session_rechecked_after_read_before_emitting_data(self):
  request=N(headers={},query_params={});actor=N(id=1,role='PETUGAS',token_version=1)
  with patch.object(use_cases,'actor',lambda a:a),patch.object(use_cases,'scope',lambda r,a:str(a.token_version)),patch.object(use_cases.repositories,'formulir',AsyncMock(return_value=({'state':'missing','ticket':None},'native'))),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=N(token_version=2))):
   with self.assertRaises(SesiBerubah):await use_cases.baca(request,actor,None,ident=3)
 async def test_closed_and_unsupported_navigate_without_post_or_fabricated_values(self):
  request=N(headers={},query_params={'kembali':'https://foreign.invalid/x'});actor=N(id=1,role='PETUGAS',token_version=1)
  t=ticket();t['status_tiket']='SELESAI'
  for raw,path in [(dict(state='partai',ticket=t),'/timbangan/transaksi/3?'),(dict(state='native',ticket=None),'/timbangan/partai/3?'),(dict(state='missing',ticket=None),'/timbangan/tiket?')]:
   with patch.object(use_cases,'actor',lambda a:a),patch.object(use_cases,'scope',lambda r,a:'same'),patch.object(use_cases,'konteks',lambda *a,**k:{}),patch.object(use_cases.repositories,'formulir',AsyncMock(return_value=(raw,'native'))),patch.object(use_cases,'butuh_akun',AsyncMock(return_value=actor)):
    data,_=await use_cases.baca(request,actor,None,ident=3)
   self.assertTrue(data['target'].startswith(path));self.assertNotIn('foreign.invalid',data['target'])
if __name__=='__main__':unittest.main()
