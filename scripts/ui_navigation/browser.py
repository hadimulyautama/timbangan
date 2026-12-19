"""Portable loopback UI delta. Actual built UI/template, synthetic read APIs only.
No production URL, credentials, DB, device or business mutation is accepted.
"""
import argparse,ast,asyncio,copy,html,json,mimetypes,re,sys,threading,time,types
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from jinja2 import Environment,FileSystemLoader
from playwright.async_api import async_playwright,expect
ROOT=Path(__file__).resolve().parents[2]
MARKERS={'/timbangan/':'react-beranda-v1','/timbangan/tiket':'react-operator-v1','/timbangan/transaksi':'react-operator-v1','/timbangan/laporan':'react-rekap-v1','/timbangan/pengaturan':'react-pengaturan-v1'}
TITLES={'/timbangan/':'Pos Timbang','/timbangan/tiket':'Tiket Aktif','/timbangan/transaksi':'Riwayat Timbang','/timbangan/laporan':'Laporan & Pemeriksaan','/timbangan/pengaturan':'Pengaturan'}
class Fixture:
 def __init__(self,root,models,out):
  self.root=root;self.models=models;self.out=out;self.overrides={};self.role='Admin';self.company=41;self.fail=None;self.delay=.08;self.requests=[]
  source=root/'app/timbangan/antrean/presentation/controllers.py';node=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef)and n.name=='canonical_assets');ns={'html':html,'os':__import__('os')};exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),ns);self.canonical=ns['canonical_assets']
  # Imports inside canonical_assets resolve only these non-secret presentation values.
  self.web=types.ModuleType('app.timbangan.web');self.web.VERSI='143' if 'shell-navigation' in source.read_text()else'142';self.cfg=types.ModuleType('app.timbangan.config');self.cfg.tsettings=types.SimpleNamespace(perusahaan_nama='Perusahaan Sintetis '+str(self.company))
 def model(self,key):
  v=copy.deepcopy(self.models[key]);v.update({k:x for k,x in self.models['context'].items()if k in v});v['scope']='synthetic-company'+str(self.company)+'-actor1';
  if 'nama'in v:v['nama']='Operator Sintetis '+str(self.company)
  if 'navigasi'in v and self.role!='Admin':v['navigasi']=[n for n in v['navigasi']if n['href']!='/timbangan/laporan']
  return v
 def document(self,path,native=False):
  if native:
   env=Environment(loader=FileSystemLoader(str(self.root/'app/timbangan/templates')))
   body=env.from_string('{% extends "base.html" %}{% block isi %}<h1>Native {{ title }}</h1><p>Fixture geometri shell Native; tanpa penulis atau data bisnis.</p>{% endblock %}').render(title=TITLES.get(path,'Cadangan'),PREFIX='/timbangan',VERSI=self.web.VERSI,PERUSAHAAN='Perusahaan Sintetis',akun=types.SimpleNamespace(id=1,nama='Operator Sintetis '+str(self.company),role_label=self.role,is_admin=self.role=='Admin'),layar={'/timbangan/':'beranda','/timbangan/tiket':'tiket','/timbangan/transaksi':'daftar','/timbangan/laporan':'laporan','/timbangan/pengaturan':'pengaturan'}.get(path,'beranda'),JUMLAH_TIKET=123,KELIPATAN_TERA=1,PRINTER_URL='',PRINTER_DEVID='')
   # Native geometry fixture does not initialize its unchanged device/queue owners.
   body=re.sub(r'<script[^>]*src="[^\"]*(?:luring|app|keadaan-baca|riwayat|navigasi-pos)\.js[^\"]*"[^>]*></script>','',body)
   return body
  old={k:sys.modules.get(k)for k in [self.web.__name__,self.cfg.__name__]};sys.modules[self.web.__name__]=self.web;sys.modules[self.cfg.__name__]=self.cfg
  try:return self.canonical((self.root/'frontend/dist/index.html').read_text(),types.SimpleNamespace(state=types.SimpleNamespace(jumlah_tiket=1)))
  finally:
   for k,v in old.items():
    if v is None:sys.modules.pop(k,None)
    else:sys.modules[k]=v
 def start(self):
  fixture=self
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def send(self,data,content='application/json',status=200,headers=None):
    data=data.encode()if isinstance(data,str)else data;self.send_response(status);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store')
    for k,v in (headers or {}).items():self.send_header(k,v)
    self.end_headers()
    try:self.wfile.write(data)
    except (BrokenPipeError,ConnectionResetError):pass
   def do_GET(self):
    u=urlsplit(self.path);p=u.path;fixture.requests.append(dict(method='GET',path=self.path,scope=self.headers.get('X-TeraFlow-Scope')))
    if p.startswith('/timbangan/static/')or p.startswith('/timbangan/antrean-assets/'):
     base=fixture.root/('app/timbangan/static' if p.startswith('/timbangan/static/')else'frontend/dist');prefix='/timbangan/static/'if p.startswith('/timbangan/static/')else'/timbangan/antrean-assets/';f=(base/p[len(prefix):].replace('updated-index-','index-')).resolve()
     if not f.is_relative_to(base.resolve())or not f.is_file():return self.send(b'',status=404)
     return self.send(f.read_bytes(),mimetypes.guess_type(str(f))[0]or'application/octet-stream')
    if p in MARKERS:
     time.sleep(fixture.delay)
     mode=fixture.overrides.get(p);native=mode=='native'or'mode'in parse_qs(u.query)
     if mode=='server-error':return self.send('Synthetic server unavailable','text/html',status=503)
     doc=fixture.document(p,native);headers={}if native else{'X-TeraFlow-Frontend':('react-antrean-v1'if p=='/timbangan/tiket'and parse_qs(u.query).get('tab',[''])[-1]=='partai'else MARKERS[p])}
     if mode=='new-bundle':doc=doc.replace('/assets/index-','/assets/updated-index-')
     if mode=='flag-off':doc=doc.replace('name="teraflow-shell-navigation" content="1"','name="teraflow-shell-navigation" content="0"')
     return self.send(doc,'text/html',headers=headers)
    if fixture.fail==p:return self.send(json.dumps({'message':'synthetic failure'}),status=503)
    if p.endswith('/konteks'):key='reportContext'if'/rekap/'in p else'context'
    elif p=='/timbangan/api/v1/beranda':key='home'
    elif p=='/timbangan/api/v1/antrean/truk':key='truk'
    elif p=='/timbangan/api/v1/antrean/partai':key='partai'
    elif p=='/timbangan/api/v1/riwayat':key='history'
    elif p=='/timbangan/api/v1/rekap':key='report'
    elif p.endswith('/selisih'):key='page'
    elif p.endswith('/katalog'):key='catalog'
    elif p=='/timbangan/keadaan':return self.send('{"n":"synthetic-v1"}')
    elif p=='/timbangan/aliran':return self.send('data: {"n":"synthetic-v1"}\n\n','text/event-stream')
    elif p.endswith('/sw.js'):return self.send('','application/javascript')
    else:return self.send(json.dumps({'message':'unknown synthetic route','path':p}),status=404)
    time.sleep(fixture.delay);return self.send(json.dumps(fixture.model(key)))
   def do_POST(self):fixture.requests.append(dict(method='POST',path=self.path));self.send(b'',status=405)
  self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.origin='http://127.0.0.1:'+str(self.server.server_port);return self
 def close(self):self.server.shutdown();self.server.server_close();self.thread.join()
async def geometry(page):
 return await page.evaluate('''() => {
 const box=e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return {x:r.x,y:r.y,w:r.width,h:r.height,font:c.fontFamily,size:c.fontSize,weight:c.fontWeight}};
 const links=[...document.querySelectorAll('#menu-timbang .bawah__isi>a')].map(a=>{const walker=document.createTreeWalker(a,NodeFilter.SHOW_TEXT);let n;while(n=walker.nextNode()){if(n.parentElement.closest('.bawah__tanda')||!n.textContent.trim())continue;const text=n.textContent.trim(),i=n.textContent.indexOf(text),range=document.createRange();range.setStart(n,i);range.setEnd(n,i+text.length);const r=range.getBoundingClientRect();return {href:a.getAttribute('href'),...box(a),tx:r.x,ty:r.y,tw:r.width,th:r.height}}});
 return {nav:box(document.querySelector('#menu-timbang')),bottom:box(document.querySelector('.tf-bottom')),links};
 }''')
async def ready(page,path):
 await expect(page.locator('main h1').first).to_have_text(TITLES[path]);await expect(page.locator('#menu-timbang a[aria-current=page]')).to_have_attribute('href',path);await expect(page.locator('main')).not_to_contain_text(re.compile('Memuat|Menyiapkan'))
def same(a,b,ignore=()):
 for k,v in a.items():
  if k in ignore:continue
  if isinstance(v,(int,float)):assert abs(v-b[k])<.2,(k,v,b[k])
  else:assert v==b[k],(k,v,b[k])
async def click(page,path,width):
 if width<900 and path!='/timbangan/pengaturan':await page.locator('.tf-bottom a[href="'+path+'"]').click()
 else:
  if width<900:await page.get_by_role('button',name='Buka menu',exact=True).click()
  await page.locator('#menu-timbang a[href="'+path+'"]').click()
async def profile(browser,fixture,out,width,theme,sidebar=226,role='Admin',company=41,baseline=False):
 fixture.role=role;fixture.company=company;ctx=await browser.new_context(viewport={'width':width,'height':900 if width>=900 else 844},service_workers='block');page=await ctx.new_page();errors=[];docs=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:docs.append(r.url)if r.is_navigation_request()and r.frame==page.main_frame else None)
 await ctx.route('https://**/*',lambda r:r.abort());await ctx.add_init_script(f"localStorage.setItem('hmu.sidebar.lebar.timbangan','{sidebar}');localStorage.setItem('pd.tema.timbang','{theme}');sessionStorage.setItem('pembuka','1');localStorage.setItem('ui-proof-sentinel','unchanged')")
 try:
  await page.goto(fixture.origin+'/timbangan/');await ready(page,'/timbangan/');start=await geometry(page);await page.evaluate('window.__nav=document.querySelector("#menu-timbang");window.__bottom=document.querySelector(".tf-bottom");window.__doc=document;window.__samples=[];window.__record=true;function record(){if(!window.__record)return;const n=document.querySelector("#menu-timbang"),r=n.getBoundingClientRect();window.__samples.push({same:n===window.__nav,bottom:document.querySelector(".tf-bottom")===window.__bottom,x:r.x,y:r.y,w:r.width,h:r.height,links:[...n.querySelectorAll(".bawah__isi>a")].map(a=>{const r=a.getBoundingClientRect(),c=getComputedStyle(a);return {href:a.getAttribute("href"),x:r.x,y:r.y,w:r.width,h:r.height,weight:c.fontWeight,size:c.fontSize}})});requestAnimationFrame(record)};record()')
  targets=['/timbangan/tiket','/timbangan/transaksi']if baseline else['/timbangan/tiket','/timbangan/transaksi']+(['/timbangan/laporan']if role=='Admin'else[])+['/timbangan/pengaturan','/timbangan/']
  steps=[]
  for path in targets:
   await click(page,path,width);await ready(page,path);g=await geometry(page);identity=await page.evaluate('document===window.__doc && document.querySelector("#menu-timbang")===window.__nav && document.querySelector(".tf-bottom")===window.__bottom');steps.append(dict(path=path,identity=identity,geometry=g))
   if not baseline:
    assert identity,(width,path)
    if width>=900:
     same(start['nav'],g['nav']);assert len(start['links'])==len(g['links'])
     for a,b in zip(start['links'],g['links']):same(a,b)
    else:same(start['bottom'],g['bottom'])
  if not baseline:
   await page.go_back();await ready(page,'/timbangan/pengaturan');assert await page.evaluate('document.querySelector("#menu-timbang")===window.__nav')
   await page.go_forward();await ready(page,'/timbangan/');assert len(docs)==1,docs
   await page.screenshot(path=str(out/f'candidate-{width}-{theme}-{sidebar}-c{company}-{role}.png'))
   assert await page.evaluate('localStorage.getItem("ui-proof-sentinel")')=='unchanged'
   await page.evaluate('window.__record=false');samples=await page.evaluate('window.__samples');assert samples and all(s['same']and s['bottom']for s in samples)
   if width>=900:
    first=samples[0]
    for s in samples:
     for k in ('x','y','w','h'):assert abs(s[k]-first[k])<.2,(k,s[k],first[k])
     assert s['links']==first['links'],(first,s)
   assert not errors,errors
  else:samples=[];assert len(docs)==3 and not any(s['identity']for s in steps)
  return dict(width=width,theme=theme,sidebar=sidebar,role=role,company=company,documents=len(docs),frames=len(samples),initial=start,steps=steps,pageerrors=errors,passed=True)
 except Exception:
  await page.screenshot(path=str(out/f'failure-{width}-{theme}.png'));(out/f'failure-{width}-{theme}.html').write_text(await page.content());raise
 finally:await ctx.close()
async def main(args):
 out=args.out.resolve();out.mkdir(parents=True,exist_ok=True);models=json.loads(args.models.read_text());proof={'profiles':[],'production':False,'db_used':False,'physical_iphone':False,'native_scope':'actual base template and canonical CSS/resize/drawer; unchanged device/queue initialization omitted'}
 async with async_playwright()as p:
  browser=await p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
  try:
   if args.baseline_root:
    f=Fixture(args.baseline_root.resolve(),models,out).start()
    try:
     proof['baseline']=await profile(browser,f,out,1280,'light',baseline=True);(out/'baseline.json').write_text(json.dumps(proof['baseline'],indent=2))
    finally:f.close()
   f=Fixture(ROOT,models,out).start()
   try:
    for width,theme,sidebar,role,company in [(1280,'light',226,'Admin',41),(1280,'dark',300,'Admin',41),(390,'light',226,'Admin',41),(390,'dark',300,'Admin',42),(1280,'light',226,'Operator',42)]:
     proof['profiles'].append(await profile(browser,f,out,width,theme,sidebar,role,company));(out/'progress.json').write_text(json.dumps(proof,indent=2))
    proof['non_get_requests']=[r for r in f.requests if r['method']!='GET'];assert not proof['non_get_requests'];proof['requests']=f.requests
   finally:f.close()
  finally:await browser.close()
 proof['outcome']='PASS';(out/'result.json').write_text(json.dumps(proof,indent=2));print(json.dumps(dict(outcome='PASS',profiles=len(proof['profiles']),baseline=bool(args.baseline_root),frames=sum(p['frames']for p in proof['profiles']),writes=0)))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--models',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--chromium',required=True);a.add_argument('--baseline-root',type=Path);asyncio.run(main(a.parse_args()))
