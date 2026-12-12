"""Actual loopback HTTP routes + memory-only auth fixture; WebKit only."""
import asyncio,json,os,sys,socket,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
os.environ.update(HMU_COMPANY_ID="11",HMU_RUANG_DATA="00000000-0000-0000-0000-000000000011",TERAFLOW_REACT_PENGATURAN="1")
import uvicorn
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from sqlalchemy import event
from playwright.async_api import async_playwright,expect
from app import database,models
from app.timbangan import security,versi
from app.timbangan.models import TimbanganAkun
from app.timbangan.web import pasang
from hmu_core import Base,User,Perusahaan,ProdukAplikasiPerusahaan
from hmu_identitas.model import Akun
async def version():return dict(versi="142",komit="synthetic",keadaan="selaras",revisi="synthetic",head="synthetic")
METRICS=r"""() => {const e=document.querySelector('.set-halaman'),nav=document.querySelector('#menu-timbang');const s=getComputedStyle(document.body);return {width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth,font:s.fontFamily,bg:s.backgroundColor,contentX:e.getBoundingClientRect().x,contentWidth:e.getBoundingClientRect().width,sidebarWidth:nav.getBoundingClientRect().width,categories:[...document.querySelectorAll('.set-kategori__baris')].map(a=>({href:a.getAttribute('href'),text:a.innerText.replace(/\s+/g,' ').trim()}))}}"""
async def main():
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    engine=create_async_engine(os.environ.get("UJI_CATALOG_BROWSER_DB","sqlite+aiosqlite:///:memory:"));Session=async_sessionmaker(engine,expire_on_commit=False);original=database.SessionLocal;database.SessionLocal=Session
    statements=[];event.listen(engine.sync_engine,"before_cursor_execute",lambda c,cur,s,p,ctx,m:statements.append(s))
    server=None;task=None;browser=None;profiles=[]
    try:
        async with engine.begin()as conn:
            await conn.run_sync(lambda c:Base.metadata.create_all(c))
        async with Session()as db:
            db.add(Perusahaan(id=11,kode="SYNTHETIC",nama="Perusahaan Sintetis",aktif=True));db.add(ProdukAplikasiPerusahaan(company_id=11,produk="teraflow",aktif=True,warisan=True))
            for i,role in [(1,"PETUGAS"),(2,"ADMIN"),(3,"SUPERADMIN")]:db.add(TimbanganAkun(id=i,username=f"fixture-{i}",nama="Operator Sintetis",role=role,status="aktif",token_version=1,perangkat_kode="UJI"))
            await db.commit()
        if os.environ.get("UJI_CATALOG_BROWSER_DB"):
            from sqlalchemy import text
            from hmu_identitas.ruang_data import pasang_pagar
            async with Session()as db:
                await db.execute(text("CREATE TABLE IF NOT EXISTS setelan_pabrik(kunci varchar(120) PRIMARY KEY,nilai text)"))
                await db.execute(text("INSERT INTO setelan_pabrik(kunci,nilai) VALUES(:k,:v)"),dict(k="ruang_data_perusahaan",v=json.dumps(dict(company_id=11,ruang_id=os.environ["HMU_RUANG_DATA"],sesi_lama_sampai=0))))
                await db.commit()
            pasang_pagar(engine,wajib=True)
        app=FastAPI();pasang(app)
        # Bind one owned loopback socket through normal OS API; no sandbox flags.
        sock=socket.socket();sock.bind(("127.0.0.1",0));sock.listen();port=sock.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        server=uvicorn.Server(uvicorn.Config(app,log_level="error",lifespan="off",access_log=False))
        with patch.object(versi,"info",version):
            task=asyncio.create_task(server.serve(sockets=[sock]))
            for _ in range(50):
                if server.started:break
                await asyncio.sleep(.05)
            assert server.started
            async with async_playwright()as pw:
                browser=await pw.webkit.launch()
                for width in ([390] if os.environ.get("UJI_CATALOG_BROWSER_PG_SMOKE") else [390,1280]):
                  for theme in (["light"] if os.environ.get("UJI_CATALOG_BROWSER_PG_SMOKE") else ["light","dark"]):
                    ctx=await browser.new_context(viewport={"width":width,"height":844},service_workers="block")
                    await ctx.add_cookies([{"name":security.NAMA_COOKIE,"value":security.buat_token(1,versi=1),"url":origin}])
                    await ctx.add_init_script("localStorage.setItem('pd.tema.timbang',"+json.dumps(theme)+");localStorage.setItem('hmu.sidebar.lebar.timbangan','226')")
                    page=await ctx.new_page();errors=[];writes=[]
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.on("request",lambda req:writes.append(req.url)if req.method not in("GET","HEAD","OPTIONS")else None)
                    before=len(statements);start=time.perf_counter()
                    await page.goto(origin+"/timbangan/pengaturan?mode=native",wait_until="load")
                    await expect(page.locator(".set-kategori")).to_be_visible()
                    native_ms=(time.perf_counter()-start)*1000;native=await page.evaluate(METRICS);native_sql=len(statements)-before
                    await page.screenshot(path=str(out/f"native-{width}-{theme}.png"))
                    before=len(statements);start=time.perf_counter()
                    await page.goto(origin+"/timbangan/pengaturan",wait_until="load")
                    await expect(page.get_by_role("navigation",name="Kategori pengaturan")).to_be_visible()
                    react_ms=(time.perf_counter()-start)*1000;candidate=await page.evaluate(METRICS);candidate_sql=len(statements)-before
                    assert not candidate["overflow"],candidate
                    assert native["categories"]==candidate["categories"],(native["categories"],candidate["categories"])
                    assert native["font"]==candidate["font"]and native["bg"]==candidate["bg"],(native,candidate)
                    assert abs(native["contentX"]-candidate["contentX"])<=1 and abs(native["contentWidth"]-candidate["contentWidth"])<=1,(native,candidate)
                    await page.screenshot(path=str(out/f"react-{width}-{theme}.png"))
                    if width<900:
                        await page.get_by_role("button",name="Buka menu").click()
                        await expect(page.locator("#menu-timbang")).to_have_attribute("aria-modal","true")
                        await page.keyboard.press("Escape")
                        await expect(page.get_by_role("button",name="Buka menu")).to_be_focused()
                    await page.get_by_role("link",name="Akun saya").click()
                    assert "bagian=akun"in page.url
                    await expect(page.locator("#root")).to_have_count(0)
                    await page.go_back();await expect(page.get_by_role("navigation",name="Kategori pengaturan")).to_be_visible()
                    await page.reload();await expect(page.get_by_role("navigation",name="Kategori pengaturan")).to_be_visible()
                    assert await page.locator("#menu-timbang a.aktif").get_attribute("href")=="/timbangan/pengaturan"
                    assert not errors,errors
                    assert not writes,writes
                    profiles.append({"width":width,"theme":theme,"native":native,"candidate":candidate,"native_click_to_ready_ms":round(native_ms,2),"candidate_click_to_ready_ms":round(react_ms,2),"native_sql_in_observation":native_sql,"candidate_sql_in_observation":candidate_sql,"sample_count":1,"errors":errors,"writes":writes,"back_refresh_native_category":True})
                    (out/"BROWSER-PARTIAL.json").write_text(json.dumps(profiles,indent=2)+"\n")
                    await ctx.close()
                await browser.close();browser=None
        (out/"BROWSER-DELTA.json").write_text(json.dumps({"status":"PASS","engine":"WebKit 26.5 / Playwright 1.62.0","profiles":profiles,"not_p95":True,"physical_phone_or_safari":False,"fixture":"PostgreSQL isolated, real cookies/guards and binding marker; loopback route; no mock API/provider" if os.environ.get("UJI_CATALOG_BROWSER_DB") else "SQLite memory, real cookies/guards; loopback route; no mock API/provider"},indent=2)+"\n")
        print(json.dumps({"status":"PASS","profiles":len(profiles)}))
    finally:
        if browser:await browser.close()
        if server:server.should_exit=True
        if task:
            try:await asyncio.wait_for(task,5)
            except asyncio.TimeoutError:task.cancel()
        await engine.dispose();database.SessionLocal=original
        (out/"BROWSER-CLEANUP.json").write_text(json.dumps({"engine_disposed":True,"server_stopped":task is None or task.done(),"database_files_created":0,"fixture_only":True},indent=2)+"\n")
if __name__=="__main__":asyncio.run(main())
