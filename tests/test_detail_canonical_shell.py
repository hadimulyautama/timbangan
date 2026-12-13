"""Presentation delta only; no database, network or application bootstrap."""
import ast,html,tempfile,types,unittest
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parents[1]
class DetailShellTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='detail-shell-fixture-')
  self.path=Path(self.tmp.name)
  self.source=(ROOT/'frontend/index.html').read_text()
  (self.path/'index.html').write_text(self.source)
  f=ROOT/'app/timbangan/detail/presentation/controllers.py'
  node=next(n for n in ast.parse(f.read_text()).body if isinstance(n,ast.FunctionDef)and n.name=='shell')
  self.forwarded=[]
  def canonical(source,request):self.forwarded.append(request);return source.replace('</head>','<meta name="canonical-shell" content="yes"></head>')
  ns={'DIST':self.path,'urlencode':urlencode,'canonical_assets':canonical,'HTMLResponse':lambda source,headers:types.SimpleNamespace(body=source,headers=headers)}
  exec(compile(ast.Module(body=[node],type_ignores=[]),str(f),'exec'),ns);self.shell=ns['shell']
 def tearDown(self):self.tmp.cleanup()
 def test_canonical_assets_boot_identity_and_native_fallback_keep_context(self):
  request=types.SimpleNamespace(query_params={'kembali':'/timbangan/tiket?tab=truk&halaman=3&batas=50'},url=types.SimpleNamespace(path='/timbangan/transaksi/17'))
  r=self.shell(request)
  self.assertEqual(self.forwarded,[request]);self.assertEqual(r.headers['X-TeraFlow-Frontend'],'react-detail-v1')
  self.assertEqual(r.headers['Cache-Control'],'no-store');self.assertIn('<title>Detail Tiket · TeraFlow</title>',r.body)
  self.assertIn('<h1>Detail Tiket</h1><p>Memuat rincian tiket…</p>',r.body)
  self.assertIn('mode=native',r.body);self.assertIn('/timbangan/transaksi/17?',r.body)
  self.assertIn('halaman%3D3',r.body);self.assertIn('canonical-shell',r.body)
  self.assertNotIn('Kembali ke Tiket Aktif',r.body)
 def test_no_request_and_quoted_query_do_not_break_noscript_link(self):
  self.assertIn('/timbangan/transaksi?mode=native',self.shell().body)
  q=types.SimpleNamespace(query_params={'kembali':'" onclick="alert(1)'},url=types.SimpleNamespace(path='/timbangan/transaksi/18'))
  r=self.shell(q);self.assertNotIn('onclick="alert',r.body);self.assertIn('mode=native',r.body)
if __name__=='__main__':unittest.main()
