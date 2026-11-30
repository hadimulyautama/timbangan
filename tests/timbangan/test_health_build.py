import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from app.timbangan import identitas_build as b

@pytest.mark.parametrize('sha',['a'*40,'secret-value','', 'A'*40])
def test_build_hanya_hash_sah_tanpa_tebakan(monkeypatch,sha):
 monkeypatch.setenv('RAILWAY_GIT_COMMIT_SHA',sha);monkeypatch.setenv('HMU_COMPANY_ID','1');monkeypatch.setenv('HMU_RUANG_DATA',str(uuid.uuid4()))
 monkeypatch.setattr(b,'BERKAS',SimpleNamespace(read_text=lambda:sha))
 info=b.identitas();assert info['app']=='teraflow' and info['company_id']==1
 assert info['build']['commit']==('a'*40 if sha=='a'*40 else None)
 assert 'secret-value' not in str(info)

def test_hash_build_yang_berbeda_tetap_unknown(monkeypatch):
 monkeypatch.setenv('RAILWAY_GIT_COMMIT_SHA','a'*40);monkeypatch.setattr(b,'BERKAS',SimpleNamespace(read_text=lambda:'b'*40))
 assert b.identitas()['build']['commit'] is None

@pytest.mark.asyncio
@pytest.mark.parametrize('aligned',[True,False])
async def test_health_mempertahankan_pemeriksaan_skema(monkeypatch,aligned):
 from app.timbangan.main import health
 from app.timbangan import skema
 state=dict(revisi='0040_uji',head='0040_uji' if aligned else '0041_uji',selaras=aligned)
 monkeypatch.setattr(skema,'keadaan',AsyncMock(return_value=state))
 r=await health();assert r['skema']==state and r['status']==('ok' if aligned else 'skema-tidak-selaras')
 assert r['health_schema']==1 and r['app']=='teraflow'
