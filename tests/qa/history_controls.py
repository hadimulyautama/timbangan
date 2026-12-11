"""Focused Native control fixture using exact template excerpt/CSS/JS.
Not full Riwayat/data/auth or a production browser session.
"""
from pathlib import Path
import sys,json,threading,tempfile,hashlib,re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
source=Path(__file__).resolve().parents[2];out=Path(sys.argv[1]).resolve();assert not out.exists();out.mkdir(mode=0o700)
cssfiles=['app.css','komponen-portal.css','teraflow.css','riwayat.css','riwayat-kontrol.css','panduan.css','beranda-tiket.css','luring.css','kerangka.css'];css='\n'.join((source/'app/timbangan/static'/n).read_text()for n in cssfiles)
script=(source/'app/timbangan/static/riwayat-kontrol.js').read_text()
# Actual control markup comes from the Native template, rendered with only
# display inputs. No alternative controls added by a test shell.
from jinja2 import Environment
from datetime import date
from types import SimpleNamespace
raw=(source/'app/timbangan/templates/daftar.html').read_text();fragment=raw[raw.index('  <header class="rh-heading">'):raw.index('  {% if filter_jumlah or f.cari %}')]
# The macro panel is a shared native primitive; preserve its actual dialog/slot
# identifiers rather than giving the test a different API.
from jinja2 import FileSystemLoader
loader=FileSystemLoader(str(source/'app/timbangan/templates'))
env=Environment(loader=loader,autoescape=True);env.filters.update(tgl=lambda v,*_:v.isoformat(),iso=lambda v:v.isoformat())
context=dict(PREFIX='/timbangan',per_halaman=20,filter_jumlah=0,arah_pilih='',jenis=[],NAMA_JENIS={},STATUS_LABEL={},ARAH_LABEL={},akun=SimpleNamespace(is_admin=True,is_super=False),f=SimpleNamespace(dari=date(2026,12,1),sampai=date(2026,12,11),cari='',jenis_kode='',status_kontrol='',status_tiket=''))
if '--active-filter'in sys.argv:context.update(filter_jumlah=2,arah_pilih='MASUK',f=SimpleNamespace(dari=date(2026,12,1),sampai=date(2026,12,11),cari='Fixture',jenis_kode='',status_kontrol='',status_tiket='TERBUKA'))
fragment='{% from "_panduan.html" import panel as panel_panduan %}'+fragment
html=env.from_string(fragment).render(**context)
native_refresh='--native-refresh'in sys.argv
checks=[]
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  path=urlsplit(self.path).path
  if path=='/style.css':body=css.encode();mime='text/css'
  elif path=='/controls.js':body=script.encode();mime='text/javascript'
  elif native_refresh and path=='/state.js':body=(source/'app/timbangan/static/keadaan-baca.js').read_bytes();mime='text/javascript'
  elif native_refresh and path=='/app.js':body=(source/'app/timbangan/static/app.js').read_bytes();mime='text/javascript'
  elif native_refresh and path=='/timbangan/aliran':body=b'data: {"n":"1","versi":"141"}\n\n';mime='text/event-stream'
  elif path in ('/','/timbangan/transaksi'):body=('<!doctype html><html data-versi="141"><head><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/style.css"></head><body class="padiflow-ui pd-timbang terik tf-pos tf-riwayat" data-akun-id="102" '+('data-segar-otomatis="1"'if native_refresh else'')+'><main class="bingkai">'+html+'</main>'+('<script src="/state.js"></script>'if native_refresh else'')+'<script src="/controls.js" defer></script>'+('<script src="/app.js" defer></script>'if native_refresh else'')+'</body></html>').encode();mime='text/html'
  else:self.send_response(404);self.end_headers();return
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();origin='http://127.0.0.1:'+str(server.server_port)
try:
 with sync_playwright()as p:
  browser=p.webkit.launch(headless=True)
  try:
   for width in (320,1440):
    for mode in ('normal','no-js','no-dialog'):
     context=browser.new_context(viewport={'width':width,'height':900},java_script_enabled=mode!='no-js',service_workers='block');page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     if mode=='no-dialog':page.add_init_script('HTMLDialogElement.prototype.showModal=undefined')
     page.goto(origin);page.get_by_role('heading',name='Riwayat Timbang',exact=True).wait_for()
     filters=page.get_by_role('button',name=re.compile(r'^Filter(?:\s*\(2\))?$'));summaries=page.locator('#rh-filters>summary');guides=page.locator('[data-rh-guide]');fallback=page.locator('[data-rh-guide-fallback]>summary')
     visible=lambda loc:sum(loc.nth(i).is_visible()for i in range(loc.count()))
     item=dict(width=width,mode=mode,filter_openers=visible(filters)+visible(summaries),guide_openers=visible(guides)+visible(fallback),errors=errors)
     if native_refresh and mode!='no-js':
      # Two real Native morphs on the same nodes must not retain duplicate
      # listeners or reset the controls to hidden/fallback server markup.
      for _ in range(2):
       page.evaluate('''async()=>{const doc=new DOMParser().parseFromString(await(await fetch(location.href)).text(),'text/html'),root=document.querySelector('.bingkai'),state=KEADAAN_BACA.ambil(root);KEADAAN_BACA.tukar(root,doc.querySelector('.bingkai'));KEADAAN_BACA.pulihkan(root,state);dispatchEvent(new Event('teraflow:data'));}''')
       assert visible(filters)+visible(summaries)==visible(guides)+visible(fallback)==1
       assert filters.is_visible()
       if mode=='normal':assert guides.is_visible()
      item['native_morphs']=2
     checks.append(item);(out/'RESULTS.json').write_text(json.dumps(checks,indent=2)+'\n')
     if '--expect-single'in sys.argv:
      assert item['filter_openers']==item['guide_openers']==1,item
      opener=filters if filters.is_visible()else summaries
      if page.locator('#rh-filters').get_attribute('open')is not None:opener.click()
      opener.focus();page.keyboard.press('Space');page.get_by_label('Dari',exact=True).wait_for()
      assert page.get_by_label('Dari',exact=True).input_value()=='2026-12-01'and page.get_by_label('Sampai',exact=True).input_value()=='2026-12-11'
      if '--active-filter'in sys.argv:assert page.locator('select[name=arah]').input_value()=='MASUK'and page.locator('select[name=tiket]').input_value()=='TERBUKA'and page.locator('form.rh-form input[type=search][name=cari]').input_value()=='Fixture'
      assert page.locator('form.rh-form').get_attribute('method')=='get'and page.locator('form.rh-form').get_attribute('action')=='/timbangan/transaksi'
      assert page.get_by_role('button',name='Terapkan filter',exact=True).is_visible()
      (guides if guides.is_visible()else fallback).click()
      if mode=='normal':page.get_by_role('dialog').wait_for();page.keyboard.press('Escape');assert guides.evaluate('(e)=>e===document.activeElement')
      else:assert page.get_by_text('Daftar menampilkan semua petugas, terbaru dahulu.',exact=False).is_visible()
      assert not errors
     page.screenshot(path=str(out/f'{mode}-{width}.png'),full_page=True);context.close()
  finally:browser.close()
finally:server.shutdown();server.server_close();thread.join(timeout=3)
(out/'MANIFEST.json').write_text(json.dumps({n:hashlib.sha256((source/'app/timbangan/static'/n).read_bytes()).hexdigest()for n in cssfiles+['riwayat-kontrol.js']},indent=2)+'\n')
print(json.dumps(checks,indent=2))
