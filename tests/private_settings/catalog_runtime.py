"""Synthetic SQLite route/auth delta. Not PostgreSQL/image proof."""
import asyncio,json,os,sys,subprocess,html
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
os.environ["TERAFLOW_REACT_PENGATURAN"]="1"
from fastapi import FastAPI
import httpx
from sqlalchemy import select,update,event,text
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from jsonschema import Draft202012Validator
from app import database,models
from app.timbangan import security,versi
from app.timbangan.models import TimbanganAkun
from app.timbangan.web import pasang
from app.timbangan.pengaturan.presentation import endpoints
from hmu_core import Base,User,Perusahaan,ProdukAplikasiPerusahaan
from hmu_identitas.model import Akun
from hmu_identitas import token
from hmu_identitas.ruang_data import klaim_sesi
API="/timbangan/api/v1/pengaturan/katalog"
async def version():return dict(versi="142",komit="synthetic",keadaan="selaras",revisi="synthetic",head="synthetic")
async def main():
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    checks=[];counts=[];original_session=database.SessionLocal
    spec=json.loads((ROOT/"contracts/openapi/pengaturan-v1.json").read_text())
    validate=Draft202012Validator({"$ref":"#/components/schemas/Catalog","components":spec["components"]}).validate
    # Reuse original catalogue literal mechanically; no copied permission rule.
    old=subprocess.check_output(["git","-C",str(ROOT),"show","8bf506c0:app/timbangan/routes/master.py"],text=True)
    import ast
    literal=next(n.value for n in ast.parse(old).body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=="KATEGORI"for t in n.targets))
    baseline=ast.literal_eval(literal)
    for company in [1,2]:
        os.environ["HMU_COMPANY_ID"]=str(company);os.environ["HMU_RUANG_DATA"]=f"00000000-0000-0000-0000-{company:012d}"
        pg=os.environ.get("UJI_CATALOG_PG_PREFIX")
        engine=create_async_engine(pg+f"catalog_c{company}" if pg else "sqlite+aiosqlite:///:memory:")
        Session=async_sessionmaker(engine,expire_on_commit=False);database.SessionLocal=Session
        sql=[];event.listen(engine.sync_engine,"before_cursor_execute",lambda conn,cursor,statement,parameters,context,executemany:sql.append(statement))
        try:
            async with engine.begin()as conn:
                await conn.run_sync(Base.metadata.create_all if pg else lambda c:Base.metadata.create_all(c,tables=[User.__table__,Akun.__table__,TimbanganAkun.__table__,Perusahaan.__table__,ProdukAplikasiPerusahaan.__table__]))
            async with Session()as db:
                db.add(Perusahaan(id=company,kode=f"UJI-{company}",nama=f"Perusahaan Sintetis {company}",aktif=True))
                db.add(ProdukAplikasiPerusahaan(company_id=company,produk="teraflow",aktif=True,warisan=True))
                for i,role in [(1,"PETUGAS"),(2,"ADMIN"),(3,"SUPERADMIN")]:
                    db.add(TimbanganAkun(id=i,username=f"fixture-{i}",nama=f"Uji C{company} R{i}",role=role,status="aktif",token_version=1,perangkat_kode="UJI"))
                await db.commit()
            if pg:
                from hmu_identitas.ruang_data import pasang_pagar
                async with Session()as db:
                    await db.execute(text("CREATE TABLE IF NOT EXISTS setelan_pabrik(kunci varchar(120) PRIMARY KEY,nilai text)"))
                    await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)"),dict(k="ruang_data_perusahaan",v=json.dumps(dict(company_id=company,ruang_id=os.environ["HMU_RUANG_DATA"],sesi_lama_sampai=0))))
                    await db.commit()
                pasang_pagar(engine,wajib=True)
            app=FastAPI();pasang(app)
            with patch.object(versi,"info",version):
              async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://fixture",trust_env=False)as client:
                assert (await client.get(API)).status_code==401;checks.append(f"C{company}:no-session")
                for i,role in [(1,"PETUGAS"),(2,"ADMIN"),(3,"SUPERADMIN")]:
                    cookie=security.buat_token(i,versi=1);client.cookies.set(security.NAMA_COOKIE,cookie)
                    sql.clear();response=await client.get(API);assert response.status_code==200,response.text
                    data=response.json();validate(data)
                    counts.append({"company":company,"role":role,"sql_statements":len(sql),"writes":sum(s.lstrip().upper().startswith(("INSERT","UPDATE","DELETE"))for s in sql)})
                    assert not counts[-1]["writes"]
                    expected=[dict(kode=k,nama=n,ket=d)for k,n,d,_ in baseline if(k!="pihak"or i!=1)and(k!="pengguna"or i==3)]
                    assert data["kategori"]==expected
                    assert data["skema"] is None if i==1 else data["skema"]["keadaan"]=="selaras"
                    assert response.headers["cache-control"]=="no-store"
                    native=await client.get("/timbangan/pengaturan?mode=native")
                    assert native.status_code==200,native.text
                    assert "react-pengaturan" not in native.headers.get("x-teraflow-frontend","")
                    for item in expected:assert item["nama"] in html.unescape(native.text)
                    shell=await client.get("/timbangan/pengaturan")
                    assert shell.headers["x-teraflow-frontend"]=="react-pengaturan-v1"
                    assert "pengaturan.css?v=142" in shell.text
                    assert (await client.get(API,headers={"X-TeraFlow-Scope":"other"})).status_code==409
                    assert (await client.get(API,headers={"X-TeraFlow-Scope":data["scope"]})).status_code==200
                    checks.extend([f"C{company}:{role}:catalogue-native-parity",f"C{company}:{role}:scope",f"C{company}:{role}:readonly-shell"])
                if pg:
                    client.cookies.set(security.NAMA_COOKIE,security.buat_token(2,versi=1))
                    for path in ["/timbangan/acuan","/timbangan/keadaan"]:
                        response=await client.get(path);assert response.status_code==200,(path,response.status_code)
                        checks.append(f"C{company}:background-{path}:200")
                    from sqlalchemy.exc import SQLAlchemyError
                    from unittest.mock import AsyncMock
                    with patch.object(endpoints,"ada_super_aktif",AsyncMock(side_effect=SQLAlchemyError("synthetic"))):
                        response=await client.get(API);assert response.status_code==503 and "kategori"not in response.json()
                        checks.append(f"C{company}:privilege-query-failed-closed")
                # A legacy Super Admin deactivated: existing first-Admin rule changes immediately.
                async with Session()as db:
                    await db.execute(update(TimbanganAkun).where(TimbanganAkun.id==3).values(status="nonaktif"));await db.commit()
                client.cookies.set(security.NAMA_COOKIE,security.buat_token(2,versi=1))
                assert any(k["kode"]=="pengguna"for k in(await client.get(API)).json()["kategori"])
                checks.append(f"C{company}:first-admin-after-super-disabled")
                async with Session()as db:
                    await db.execute(update(TimbanganAkun).where(TimbanganAkun.id==2).values(token_version=2));await db.commit()
                assert(await client.get(API)).status_code==401;checks.append(f"C{company}:revocation")
                foreign=token.buat_token(security._kunci(),akun_id=1,versi=1,umur_detik=60,ekstra={"company_id":3-company,"ruang_id":f"00000000-0000-0000-0000-{3-company:012d}"})
                client.cookies.set(security.NAMA_COOKIE,foreign);assert(await client.get(API)).status_code==401
                expired=token.buat_token(security._kunci(),akun_id=1,versi=1,umur_detik=-5,ekstra=klaim_sesi())
                client.cookies.set(security.NAMA_COOKIE,expired);assert(await client.get(API)).status_code==401
                checks.extend([f"C{company}:foreign-company",f"C{company}:expiry"])
                client.cookies.set(security.NAMA_COOKIE,security.buat_token(1,versi=1))
                assert(await client.post(API,json={})).status_code==405
                assert "x-teraflow-frontend"not in(await client.get("/timbangan/pengaturan?ok=Synthetic")).headers
                with patch.dict(os.environ,{"TERAFLOW_REACT_PENGATURAN":"0"}):
                    native=await client.get("/timbangan/pengaturan");assert native.status_code==200 and"react-pengaturan"not in native.headers.get("x-teraflow-frontend","")
                checks.extend([f"C{company}:no-writer",f"C{company}:flash-preserved",f"C{company}:flag-rollback"])
        finally:
            await engine.dispose();database.SessionLocal=original_session
    receipt={"status":"PASS","checks":checks,"check_count":len(checks),"query_counts":counts,"query_count_limit":"schema/version probe stubbed equally; not production request totals","fixture":"PostgreSQL isolated databases + binding markers; real legacy-cookie auth, role/product guards" if os.environ.get("UJI_CATALOG_PG_PREFIX") else "SQLite memory; real legacy-cookie auth, role/product guards; no auth override","postgresql":bool(os.environ.get("UJI_CATALOG_PG_PREFIX")),"rust_changed":False,"cleanup":{"engines_disposed":2,"database_files_created":0,"production_touched":False}}
    (out/"API-DELTA.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt))
if __name__=="__main__":asyncio.run(main())
