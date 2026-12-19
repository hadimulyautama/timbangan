"""Presentation-only XSS and metadata boundary; no database fixture."""
import ast,html,sys,types
from pathlib import Path
from unittest import TestCase,main
from unittest.mock import patch
class CanonicalAssetsTests(TestCase):
 def setUp(self):
  source=Path(__file__).parents[1]/'app/timbangan/antrean/presentation/controllers.py'
  tree=ast.parse(source.read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='canonical_assets')
  ns={'html':html};exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),ns)
  web=types.ModuleType('app.timbangan.web');web.VERSI='142'
  config=types.ModuleType('app.timbangan.config');config.tsettings=types.SimpleNamespace(perusahaan_nama='Fixture "><script>alert(1)</script>&')
  self.modules=patch.dict(sys.modules,{web.__name__:web,config.__name__:config});self.modules.start()
  self.assets=ns['canonical_assets']
 def tearDown(self):self.modules.stop()
 def test_company_is_escaped_without_replacing_react_content(self):
  result=self.assets('<html><head><meta name="theme-color" content="#326e45"></head><body><div id="root">React</div></body></html>')
  self.assertNotIn('<script>alert(1)</script>',result)
  self.assertIn('Fixture &quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;&amp;',result)
  self.assertIn('/static/teraflow.css?v=142',result);self.assertIn('IBM+Plex+Sans',result)
  self.assertIn('content="#f1f5fa"',result);self.assertIn('<div id="root">React</div>',result)
 def test_invalid_counts_are_not_injected(self):
  for count in [-1,'"><script>bad</script>',True,None]:
   with self.subTest(count=count):
    result=self.assets('<head></head><body></body>',types.SimpleNamespace(state=types.SimpleNamespace(jumlah_tiket=count)))
    self.assertIn('name="teraflow-open-tickets" content="0"',result)
    self.assertNotIn('<script>bad</script>',result)
 def test_navigation_assets_flag_and_width_bootstrap_are_shared(self):
  import os
  source='<html><head></head><body><div id="root"></div></body></html>'
  for flag in ['0','1']:
   with patch.dict(os.environ,{'TERAFLOW_SHELL_NAVIGATION':flag}):
    result=self.assets(source)
   self.assertIn('name="teraflow-shell-navigation" content="'+flag+'"',result)
   for asset in ['shell-navigation','pengaturan','riwayat-kontrol','panduan']:
    self.assertIn('/static/'+asset+'.css?v=142',result)
   self.assertLess(result.index('hmu.sidebar.lebar.timbangan'),result.index('<link rel="stylesheet"'))
if __name__=='__main__':main()
