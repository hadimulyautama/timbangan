"""Image-only synthetic helper. Never import/run against a non-owned database."""
import asyncio, hashlib, json, os, re, sys
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA="0051_pengiriman_pk"
META={"hmu_monitoring_sources","hmu_usage_events","kantor_heartbeat"}
def guard():
    owner=os.environ["TF_GATE_OWNER"];company=int(os.environ["HMU_COMPANY_ID"])
    u=urlsplit(os.environ["DATABASE_URL"])
    assert re.fullmatch("[0-9a-f]{12}",owner) and company in (1,2)
    assert u.scheme=="postgresql+asyncpg" and u.hostname=="fixture-pg" and u.port==5432
    assert u.username=="fixture" and u.password and not u.query and not u.fragment
    assert u.path==f"/tf_settings_{owner}_c{company}"
    assert os.environ["HMU_RUANG_DATA"]==f"00000000-0000-0000-0000-{company:012d}"
    return owner,company,u
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
async def seed():
    _,company,_=guard()
    from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
    from sqlalchemy import text
    from app import models
    from app.models import Supplier,Pelanggan
    from hmu_core import Base,Perusahaan,ProdukAplikasiPerusahaan
    from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganPenimbangan
    from app.timbangan.security import hash_sandi
    from app.timbangan import service,skema
    from app.timbangan.db import hari_ini,sekarang
    from decimal import Decimal
    assert skema._head_dari_berkas()==SCHEMA
    engine=create_async_engine(os.environ["DATABASE_URL"])
    try:
        async with engine.begin()as c:await c.run_sync(Base.metadata.create_all)
        Session=async_sessionmaker(engine,expire_on_commit=False)
        async with Session()as db:
            await db.execute(text("CREATE TABLE setelan_pabrik(kunci varchar(120) PRIMARY KEY,nilai text NOT NULL)"))
            await db.execute(text("INSERT INTO setelan_pabrik VALUES(:k,:v)"),dict(k="ruang_data_perusahaan",v=json.dumps(dict(company_id=company,ruang_id=os.environ["HMU_RUANG_DATA"],sesi_lama_sampai=0))))
            # Prepared aligned schema, NOT proof of running migration history.
            await db.execute(text("CREATE TABLE alembic_version_timbangan(version_num varchar(64) PRIMARY KEY)"))
            await db.execute(text("INSERT INTO alembic_version_timbangan VALUES(:v)"),dict(v=SCHEMA))
            db.add(Perusahaan(id=company,kode=f"FIXTURE-{company}",nama=f"Perusahaan Sintetis {company}",aktif=True))
            db.add(ProdukAplikasiPerusahaan(company_id=company,produk="teraflow",aktif=True,warisan=True))
            db.add(TimbanganAkun(id=1,username="fixture-operator",nama=f"Operator Sintetis {company}",role="PETUGAS",status="aktif",token_version=1,password_hash=hash_sandi(os.environ["TF_GATE_LOGIN_PASSWORD"]),perangkat_kode="UJI"))
            await db.commit()
            db.add(Supplier(nama_supplier=f"Pemasok Sintetis C{company}",kledo_contact_id=990000+company))
            await db.commit()
            db.add(Pelanggan(id=1,nama_pelanggan=f"Pemilik Sintetis C{company} A",kledo_contact_id=991000+company))
            db.add(Pelanggan(id=2,nama_pelanggan=f"Pemilik Sintetis C{company} B",kledo_contact_id=992000+company))
            await db.commit()
            await db.execute(text("CREATE TABLE jasa(id integer PRIMARY KEY,kode text,pelanggan_id integer,status text)"))
            await db.execute(text("INSERT INTO jasa VALUES(45,'JS-SYN-A',1,'berjalan'),(46,'JS-SYN-B',2,'berjalan')"))
            await db.commit()
            await service.pastikan_jenis(db)
            db.add(TimbanganTransaksi(id=1,kode=f"FIXTURE-C{company}-KEEP",tanggal=hari_ini(),arah="MASUK",jenis_kode="GABAH_BASAH",pihak_nama=f"Canary Sintetis C{company}",timbang1_kg=Decimal("800.125"),timbang1_waktu=sekarang(),timbang1_petugas_id=1,status_tiket="TERBUKA",status_transaksi="AKTIF"))
            db.add(TimbanganTransaksi(id=2,kode=f"FIXTURE-C{company}-DONE",tanggal=hari_ini(),arah="MASUK",jenis_kode="GABAH_BASAH",pihak_nama=f"Selesai Sintetis C{company}",timbang1_kg=Decimal("600.125"),timbang1_waktu=sekarang(),timbang1_petugas_id=1,timbang2_kg=Decimal("100"),timbang2_waktu=sekarang(),timbang2_petugas_id=1,berat_barang_kg=Decimal("500.125"),status_tiket="SELESAI",status_transaksi="AKTIF"))
            db.add(TimbanganTransaksi(id=3,kode=f"FIXTURE-C{company}-VOID",tanggal=hari_ini(),arah="MASUK",jenis_kode="GABAH_BASAH",pihak_nama=f"Batal Sintetis C{company}",timbang1_kg=Decimal("200.125"),timbang1_waktu=sekarang(),timbang1_petugas_id=1,status_tiket="TERBUKA",status_transaksi="VOID"))
            db.add(TimbanganTransaksi(id=4,kode=f"FIXTURE-C{company}-PARTAI",tanggal=hari_ini(),arah="MASUK",jenis_kode="GABAH_BASAH",pihak_nama=f"Partai Sintetis C{company}",cara_timbang="PARTAI",timbang1_kg=Decimal("50.125"),timbang1_waktu=sekarang(),timbang1_petugas_id=1,status_tiket="TERBUKA",status_transaksi="AKTIF"))
            await db.flush()
            db.add(TimbanganPenimbangan(transaksi_id=4,urutan=1,berat_kg=Decimal("50.125"),waktu=sekarang(),petugas_id=1))
            await db.commit()
        return {"prepared_current_schema":SCHEMA,"fixture_only":True}
    finally:await engine.dispose()
async def snapshot():
    _,company,_=guard()
    import asyncpg
    c=await asyncpg.connect(os.environ["DATABASE_URL"].replace("postgresql+asyncpg://","postgresql://",1))
    try:
        names=[r[0]for r in await c.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")]
        tables={};logins=[]
        for name in names:
            assert re.fullmatch("[a-z_][a-z0-9_]*",name)
            if name in META:continue
            rows=await c.fetch(f'SELECT to_jsonb(t)::text FROM "{name}" t LIMIT 1001')
            assert len(rows)<=1000
            data=[]
            for row in rows:
                x=json.loads(row[0])
                if name=="timbangan_akun":
                    x.pop("terakhir_login",None);x.pop("updated_at",None)
                if name=="timbangan_audit"and x["aksi"]=="LOGIN":
                    assert x["entitas"]=="akun"and str(x["entitas_id"])=="1"and x["akun_id"]==1
                    assert x["nilai_sebelum"]is None and x["nilai_sesudah"]is None
                    logins.append({"id":x["id"],"hash":digest(x)})
                else:data.append(x)
            tables[name]=digest(sorted(data,key=lambda x:json.dumps(x,sort_keys=True)))
        schema=await c.fetch("SELECT table_name,column_name,data_type,is_nullable,column_default FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name,ordinal_position")
        schema=[list(x)for x in schema if x["table_name"]not in META]
        indexes=await c.fetch("SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY tablename,indexname")
        indexes=[list(x)for x in indexes if x["tablename"]not in META]
        constraints=await c.fetch("SELECT cl.relname,co.conname,pg_get_constraintdef(co.oid) FROM pg_constraint co JOIN pg_class cl ON co.conrelid=cl.oid JOIN pg_namespace n ON cl.relnamespace=n.oid WHERE n.nspname='public' ORDER BY cl.relname,co.conname")
        constraints=[list(x)for x in constraints if x[0]not in META]
        canary=await c.fetchval("SELECT timbang1_kg::text FROM timbangan_transaksi WHERE id=1")
        assert canary=="800.125"
        return {"company":company,"tables":tables,"schema":digest([schema,indexes,constraints]),"login_records":sorted(logins,key=lambda x:x["id"]),"canary_kg":canary}
    finally:await c.close()
def assets():
    root=Path("/app/frontend/dist");data=[]
    for p in sorted(root.rglob("*")):
        if p.is_file():
            assert not p.is_symlink()
            data.append({"path":p.relative_to(root).as_posix(),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
    assert any(x["path"]=="index.html"for x in data)
    return data
if __name__=="__main__":
    action=sys.argv[1]
    answer=assets()if action=="assets"else asyncio.run(seed()if action=="seed"else snapshot()if action=="snapshot"else asyncio.sleep(0))
    if action not in("assets","seed","snapshot"):raise SystemExit(2)
    print(json.dumps(answer,separators=(",",":")))
