"""Canonical disposable PostgreSQL: real cookie/auth -> Native/Rust reads."""
import asyncio,base64,hashlib,hmac,json,os,sys,time
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(os.environ['UJI_REKAP_OUT']).resolve();SOURCE=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(SOURCE),str(SOURCE/'tests/timbangan')]
import httpx
from fastapi import FastAPI
from sqlalchemy import text,select
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app import database,models
from hmu_core import User,Warehouse,LokasiPabrik,PenempatanGudang,Perusahaan,KeanggotaanPerusahaan,ProdukAplikasiPerusahaan,AksesProdukAnggota
from hmu_identitas.model import Akun as ProduksiAkun
from hmu_identitas.ruang_data import pasang_pagar,klaim_sesi
from app.timbangan.models import TimbanganAkun,TimbanganTransaksi,TimbanganPemeriksaan
from app.timbangan import service,security,riwayat_rust as reader
from app.timbangan.db import hari_ini,sekarang
from app.timbangan.web import pasang
from data_laporan import isi_laporan
from app.timbangan.rekap.persistence import dao
from jsonschema import Draft202012Validator,FormatChecker
COMPANY=int(os.environ['FIXTURE_COMPANY']);ROOM=os.environ['HMU_RUANG_DATA']
engine=create_async_engine(os.environ['DATABASE_URL']);Session=async_sessionmaker(engine,expire_on_commit=False);database.SessionLocal=Session
app=FastAPI();pasang(app)
async def fingerprint():
    async with engine.connect() as c:
        out={}
        for t in await c.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")):
            assert t.replace('_','').isalnum()
            out[t]=list((await c.execute(text('SELECT count(*),md5(coalesce(string_agg(md5(row_to_json(x)::text),\'\' ORDER BY md5(row_to_json(x)::text)),\'\')) FROM "'+t+'" x'))).one())
        return out
async def seed():
    async with Session() as db:
        db.add(Perusahaan(id=COMPANY,kode='FIX'+str(COMPANY),nama='Perusahaan sintetis '+str(COMPANY),aktif=True))
        db.add_all([Warehouse(id=1,nama_gudang='Gudang1',kode_fungsi='g1',aktif=True),Warehouse(id=2,nama_gudang='Gudang2',kode_fungsi='g2',aktif=True)]);await db.flush()
        db.add(LokasiPabrik(id=1,company_id=COMPANY,kode='fixture',nama='Lokasi sintetis'));await db.flush()
        db.add_all([PenempatanGudang(warehouse_id=i,company_id=COMPANY,lokasi_pabrik_id=1) for i in (1,2)])
        await db.flush()
        await db.execute(text('INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)'),dict(k='ruang_data_perusahaan',v=json.dumps(dict(company_id=COMPANY,ruang_id=ROOM,sesi_lama_sampai=0))))
        for i,role in [(1,'operator'),(2,'admin'),(3,'superadmin')]:
            db.add(User(id=i,nama='Uji'+str(i),role=role,default_warehouse_id=2,status='aktif'));await db.flush()
            db.add(ProduksiAkun(id=10+i,user_id=i,username='u'+str(i),password_hash='not-a-login',status='aktif',token_version=1));await db.flush()
            db.add(TimbanganAkun(id=100+i,akun_id=10+i,user_id=i,username='u'+str(i),nama='Uji'+str(i),role='PETUGAS' if i==1 else 'ADMIN' if i==2 else 'SUPERADMIN',status='aktif',perangkat_kode='P'+str(i),token_version=99))
            if i!=3:db.add(KeanggotaanPerusahaan(company_id=COMPANY,user_id=i,peran=role,aktif=True))
        db.add(ProdukAplikasiPerusahaan(company_id=COMPANY,produk='teraflow',aktif=True,warisan=False));await db.flush()
        for i,role in [(1,'operator'),(2,'admin')]:db.add(AksesProdukAnggota(company_id=COMPANY,user_id=i,produk='teraflow',peran=role,aktif=True))
        await service.pastikan_jenis(db);await db.commit()
    ids,_=await isi_laporan(Session)
    async with Session() as db:
        for n in range(47):
            db.add(TimbanganTransaksi(kode=f'C{COMPANY}-ROW-{n:02}',tanggal=hari_ini(),arah='MASUK',jenis_kode='GABAH_BASAH',pihak_nama=f'Company{COMPANY} customer',timbang1_kg=20,timbang1_waktu=sekarang(),timbang1_petugas_id=102,status_tiket='TERBUKA',status_transaksi='AKTIF',status_kontrol='INVESTIGASI'))
        db.add(TimbanganPemeriksaan(transaksi_id=ids[2],status='DITELUSURI'))
        await db.commit()
    pasang_pagar(engine,wajib=True)

async def main():
    try:
        await seed()
        if os.environ.get('UJI_CANONICAL_SHELL_ONLY')=='1':
            from canonical_shell_image import run_images
            await run_images(ROOT,security,COMPANY,fingerprint,Session)
            return
        if os.environ.get('UJI_RIWAYAT_KONTROL_ONLY')=='1':
            from history_controls_image import run_images
            await run_images(ROOT,security,COMPANY,fingerprint)
            return
        await reader.mulai();assert reader._PROSES is not None
        before=await fingerprint();results=[];spec=json.loads((SOURCE/'contracts/openapi/rekap-v1.json').read_text())
        def validate(data,name):Draft202012Validator({'$ref':'#/components/schemas/'+name,'components':spec['components']},format_checker=FormatChecker()).validate(data)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture',trust_env=False) as c:
            for role in (1,2,3):
                c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(10+role,versi=1))
                for path in ['/timbangan/api/v1/rekap','/timbangan/api/v1/rekap/konteks','/timbangan/api/v1/rekap/selisih']:
                    r=await c.get(path);assert r.status_code==(403 if role==1 else 200),(role,path,r.status_code,r.text[:100])
                    if role!=1:validate(r.json(),'Context' if path.endswith('konteks') else 'Page' if path.endswith('selisih') else 'Report')
                results.append({'role':role,'status':403 if role==1 else 200})
            c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(12,versi=1))
            for f in [{},{'dari':str(hari_ini()),'sampai':str(hari_ini())},{'dari':str(hari_ini()-timedelta(days=365)),'sampai':str(hari_ini())},{'dari':'1999-01-01','sampai':'1999-01-02'},{'dari':'2099-01-01','sampai':'2000-01-01'},{'dari':'bad','sampai':'2000-01-01'}]:
                os.environ['TERAFLOW_RUST_REKAP']='0';native=await c.get('/timbangan/api/v1/rekap',params=f)
                os.environ['TERAFLOW_RUST_REKAP']='1';rust=await c.get('/timbangan/api/v1/rekap',params=f)
                assert native.status_code==rust.status_code==200 and native.json()==rust.json(),(f,native.text,rust.text)
                assert rust.headers['x-teraflow-rekap-reader']=='laravel-rust',rust.headers
                assert rust.json()['ringkasan']['jumlah_pemeriksaan_terbuka']==4
            for size in (10,20,50,100):
                pages=[]
                for page in range(1,(51+size-1)//size+1):
                    r=await c.get('/timbangan/api/v1/rekap/selisih',params={'batas':size,'halaman':page});assert r.status_code==200
                    p=r.json();validate(p,'Page');assert p['total']==51 and len(p['baris'])<=size
                    pages.extend(row['id'] for row in p['baris'])
                    assert f'Company{83-COMPANY}' not in r.text
                assert len(pages)==len(set(pages))==51 and pages==sorted(pages,reverse=True)
            scope=(await c.get('/timbangan/api/v1/rekap/konteks')).json()['scope']
            assert (await c.get('/timbangan/api/v1/rekap',headers={'X-TeraFlow-Scope':'foreign'})).status_code==409
            foreign=security._token.buat_token(security._kunci(),akun_id=12,versi=1,umur_detik=60,ekstra={security.TANDA_BERSAMA:1,'company_id':83-COMPANY,'ruang_id':ROOM})
            c.cookies.set(security.NAMA_COOKIE,foreign);assert (await c.get('/timbangan/api/v1/rekap')).status_code==401
            c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(12,versi=1))
            params={'dari':str(hari_ini()-timedelta(days=30)),'sampai':str(hari_ini()),'status':sorted(service.logic.STATUS_WAJIB_PERIKSA)}
            def proof(change):
                p={**klaim_sesi(),'actor':102,'role':'ADMIN','exp':int(time.time())+2,'path':'/timbangan/api/v1/rekap','contract':1,'params':params,**change}
                encoded=base64.urlsafe_b64encode(json.dumps(p,separators=(',',':')).encode()).decode().rstrip('=');sig=base64.urlsafe_b64encode(hmac.new(reader._KUNCI,encoded.encode(),hashlib.sha256).digest()).decode().rstrip('=')
                return {'x-riwayat-proof':encoded,'x-riwayat-signature':sig}
            for change in [{'role':'PETUGAS'},{'company_id':83-COMPANY},{'ruang_id':'foreign'},{'exp':int(time.time())-1},{'path':'/timbangan/api/v1/detail'},{'actor':0}]:assert (await reader._KLIEN.get('/api/v1/rekap',headers=proof(change))).status_code==403,change
            assert (await reader._KLIEN.get('/api/v1/rekap')).status_code==403
            csv_before=(await c.get('/timbangan/ekspor.csv')).content
            concurrent=await asyncio.gather(*(c.get('/timbangan/api/v1/rekap') for _ in range(6)))
            assert all(r.status_code==200 and r.json()==concurrent[0].json() for r in concurrent)
            async with engine.connect() as conn:
                pool=(await conn.execute(text("SELECT count(*) FILTER(WHERE application_name='teraflow-riwayat-laravel-rust'),count(*) FILTER(WHERE application_name='teraflow-riwayat-laravel-rust' AND state='idle in transaction') FROM pg_stat_activity WHERE datname=current_database()"))).one()
                assert pool[0]<=2 and pool[1]==0
            reader._PROSES.kill();await reader._PROSES.wait()
            fallback=await c.get('/timbangan/api/v1/rekap');assert fallback.status_code==200 and fallback.headers['x-teraflow-rekap-reader']=='native'
            await reader.tutup();await reader.mulai()
            recovered=await c.get('/timbangan/api/v1/rekap');assert recovered.headers['x-teraflow-rekap-reader']=='laravel-rust' and recovered.json()==fallback.json()
            assert (await c.get('/timbangan/ekspor.csv')).content==csv_before
            assert await fingerprint()==before,'GET changed a business/identity/audit table'
            # Actual canonical revocation, on disposable fixture identities.
            async with Session() as db:
                account=await db.get(ProduksiAkun,12);account.token_version=2;await db.commit()
            revoked=await fingerprint()
            for path in ['/timbangan/api/v1/rekap','/timbangan/api/v1/rekap/konteks','/timbangan/api/v1/rekap/selisih']:
                assert (await c.get(path)).status_code==401
            assert await fingerprint()==revoked
            async with Session() as db:
                account=await db.get(ProduksiAkun,12);account.token_version=1
                grant=await db.scalar(select(AksesProdukAnggota).where(AksesProdukAnggota.company_id==COMPANY,AksesProdukAnggota.user_id==2,AksesProdukAnggota.produk=='teraflow'));grant.aktif=False;await db.commit()
            revoked=await fingerprint()
            for path in ['/timbangan/api/v1/rekap','/timbangan/api/v1/rekap/konteks','/timbangan/api/v1/rekap/selisih']:
                assert (await c.get(path)).status_code==403
            assert await fingerprint()==revoked
            c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(13,versi=1));assert (await c.get('/timbangan/api/v1/rekap')).status_code==200
            async with Session() as db:
                grant=await db.scalar(select(AksesProdukAnggota).where(AksesProdukAnggota.company_id==COMPANY,AksesProdukAnggota.user_id==2,AksesProdukAnggota.produk=='teraflow'));grant.aktif=True;await db.commit()
            c.cookies.set(security.NAMA_COOKIE,security.buat_token_bersama(12,versi=1));assert (await c.get('/timbangan/api/v1/rekap')).status_code==200
            # Corrected/closed synthetic sheet: compare reads on both sides of
            # the actual COMMIT, with fresh snapshots. This is fixture-only.
            async with Session() as db:
                sheet=await db.scalar(select(TimbanganPemeriksaan).where(TimbanganPemeriksaan.status=='DIBUKA'));sheet.status='SELESAI';await db.commit()
            after_write=await fingerprint()
            os.environ['TERAFLOW_RUST_REKAP']='0';a=await c.get('/timbangan/api/v1/rekap')
            os.environ['TERAFLOW_RUST_REKAP']='1';b=await c.get('/timbangan/api/v1/rekap');assert a.json()==b.json() and b.json()['ringkasan']['jumlah_pemeriksaan_terbuka']==3
            assert await fingerprint()==after_write
            if os.environ.get('UJI_REKAP_BROWSER')=='1':
                from browser import run
                await run(app,security,COMPANY)
            if os.environ.get('UJI_REKAP_MEASURE')=='1' and COMPANY==41:
                from measure import run
                await run(c,engine,ROOT)
            assert await fingerprint()==after_write
            telemetry={}
            if os.environ.get('UJI_REKAP_IMAGES')=='1' and COMPANY==41:
                from image_suite import run_images
                await run_images(ROOT,security,COMPANY)
                after_images=await fingerprint()
                assert set(after_images)==set(after_write)
                changed={t for t in after_images if after_images[t]!=after_write[t]}
                assert changed=={'hmu_monitoring_sources','hmu_usage_events'},changed
                async with Session() as db:
                    source=(await db.execute(text('SELECT company_id,aplikasi,versi FROM hmu_monitoring_sources'))).all()
                    usage=(await db.execute(text('SELECT company_id,aplikasi,jenis_akun,akun_id,user_id,peran,warehouse_id,jenis,kode,metode FROM hmu_usage_events'))).all()
                    assert [tuple(x) for x in source]==[(COMPANY,'teraflow','')]
                    assert [tuple(x) for x in usage]==[(COMPANY,'teraflow','anonim',0,None,'',None,'respons_web','401','GET')], {'synthetic_usage': [tuple(x) for x in usage]}
                telemetry={'source_rows':1,'intentional_unsigned_401_rows':1,'all_other_tables_equal':True}
            (ROOT/f'entry-{COMPANY}.json').write_text(json.dumps({'company':COMPANY,'role_cases':results,'native_rust_parity_periods':6,'page_sizes':[10,20,50,100],'private_role_tenant_path_expiry_denied':True,'foreign_session_401':True,'scope_409':True,'canonical_token_revoke_401':True,'canonical_product_revoke_403':True,'concurrent_reads':6,'pool_max':pool[0],'idle_in_transaction':pool[1],'reader_restart':True,'canonical_csv_equal':True,'get_fingerprints_equal':True,'validated_technical_monitoring':telemetry,'synthetic_post_commit_freshness':True,'production':False},indent=2))
    finally:await reader.tutup();await engine.dispose()
asyncio.run(main())
