"""New routing/manifest and form probe only; existing official lifecycle core reused."""
import inspect,json,os,subprocess,tempfile,unittest
from pathlib import Path
import yaml
import image_gate as gate
ROOT=Path(__file__).resolve().parents[2]
def git(repo,*args,input=None):return subprocess.check_output(['git','-C',str(repo),*args],input=input)
class SecondGateWiring(unittest.TestCase):
 def test_only_exact_one_manual_profile_no_full_ci_preview_or_timeout_growth(self):
  w=yaml.safe_load((ROOT/'.github/workflows/uji.yml').read_text());events=w.get('on',w.get(True));self.assertNotIn('pull_request',events);self.assertEqual(events['push']['branches'],['codex/teraflow-history-controls-release-20261211','codex/teraflow-canonical-shell-20261212']);self.assertIn('timbang-kedua-image',events['workflow_dispatch']['inputs']['cakupan']['options']);self.assertEqual(events['workflow_dispatch']['inputs']['cakupan']['default'],'semua')
  j=w['jobs']['timbang-kedua-image'];self.assertEqual(j['timeout-minutes'],50);self.assertEqual(j['permissions'],{'contents':'read'});self.assertIn("inputs.cakupan == 'timbang-kedua-image'",j['if']);self.assertIn('refs/heads/codex/teraflow-inbound-second-image-20261216',j['if']);self.assertIn("github.run_attempt == '1'",j['if']);self.assertFalse(j['concurrency']['cancel-in-progress'])
  for key,other in w['jobs'].items():
   if key!='timbang-kedua-image':self.assertNotIn("'timbang-kedua-image'",other.get('if',''));self.assertIn('inputs.cakupan',other['if'])
  setup=next(s for s in j['steps']if s.get('uses','').startswith('actions/setup-python'));self.assertEqual(str(setup['with']['python-version']),'3.11.18')
  work=next(s for s in j['steps']if s.get('id')=='second_lifecycle');self.assertIn('--budget 2400',work['run']);self.assertEqual(work['env']['GATE_OUT'],'${{ runner.temp }}/timbang-kedua-image-gate')
  tooling=next(s for s in j['steps']if s.get('name')=='Check changed manual workflow routing only');self.assertEqual(tooling['env'].get('CANDIDATE_SHA'),'${{ github.sha }}')
  uploads=[s for s in j['steps']if s.get('uses','').startswith('actions/upload-artifact')];self.assertEqual(len(uploads),0);self.assertTrue(any(s.get('name')=='Record validated redacted receipts in official job log' for s in j['steps']));self.assertFalse(any('actions/cache' in s.get('uses','') for s in j['steps']));self.assertFalse(any('cache' in s.get('with',{}) for s in j['steps']));self.assertEqual(gate.ARTIFACT_AGGREGATE,262144)
  code=inspect.getsource(gate.execute);self.assertLess(code.index('postgres_authenticated_barrier'),code.index('d.run("build"'));self.assertIn('TERAFLOW_REACT_TIMBANG_KEDUA',code);self.assertIn('TERAFLOW_RUST_TIMBANG_KEDUA',code);self.assertIn('same_snapshot(snapshots[company],after,count)',code)
  browser=inspect.getsource(gate.browser_smoke);self.assertIn('ctx.set_offline(True)',browser);self.assertIn('[name=kunci]',browser);self.assertNotIn('ignore_https_errors',browser);self.assertNotIn('--disable',browser);self.assertNotIn('route(',browser)
 def test_log_delivery_requires_both_receipts_and_bounded_parseable_json(self):
  w=yaml.safe_load((ROOT/'.github/workflows/uji.yml').read_text());j=w['jobs']['timbang-kedua-image'];step=next(s for s in j['steps']if s.get('name')=='Record validated redacted receipts in official job log');code=step['run'].split("python - <<'PYTHON'\n",1)[1].rsplit('PYTHON',1)[0];compile(code,'receipt-log','exec')
  with tempfile.TemporaryDirectory(prefix='second-log-proof-',dir=ROOT.parent)as tmp:
   root=Path(tmp);art=root/'artifacts';art.mkdir();env={**os.environ,'GATE_OUT':str(root)}
   (art/'receipt.json').write_text(json.dumps({'status':'PASS','cleanup':{'all_owned_absent':True}}));(art/'cleanup-receipt.json').write_text(json.dumps({'all_owned_absent':True}))
   r=subprocess.run([os.sys.executable,'-c',code],env=env,capture_output=True,text=True);self.assertEqual(r.returncode,0);lines=r.stdout.splitlines();self.assertEqual(len(lines),2);self.assertTrue(all(x.startswith('HMU_REDACTED_RECEIPT ')for x in lines));self.assertTrue(json.loads(lines[1].split(' ',2)[2])['all_owned_absent'])
   (art/'cleanup-receipt.json').unlink();r=subprocess.run([os.sys.executable,'-c',code],env=env,capture_output=True,text=True);self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,'')
   (art/'cleanup-receipt.json').write_text(json.dumps({'too_large':'x'*32769}));r=subprocess.run([os.sys.executable,'-c',code],env=env,capture_output=True,text=True);self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,'')
 def test_exact_product_and_direct_parent_guard_rejects_new_parent_extra_path_blob_or_symlink(self):
  current=os.environ['CANDIDATE_SHA'];self.assertEqual(gate.source(ROOT,current)['product_files'],43)
  with tempfile.TemporaryDirectory(prefix='second-guard-',dir=ROOT.parent)as tmp:
   repo=Path(tmp)/'repo.git';subprocess.run(['git','clone','--shared','--bare',str(ROOT),str(repo)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   def commit(tree,parent):
    env={**os.environ,'GIT_AUTHOR_NAME':'Synthetic guard','GIT_AUTHOR_EMAIL':'fixture@example.invalid','GIT_COMMITTER_NAME':'Synthetic guard','GIT_COMMITTER_EMAIL':'fixture@example.invalid'};return subprocess.check_output(['git','--git-dir',str(repo),'commit-tree',tree,'-p',parent,'-m','synthetic guard'],env=env).decode().strip()
   tree=git(repo,'rev-parse',current+'^{tree}').decode().strip()
   with self.assertRaises(gate.GateError):gate.source(repo,commit(tree,current))
   index=Path(tmp)/'index'
   def changed(path,mode,blob):
    env={**os.environ,'GIT_INDEX_FILE':str(index)};subprocess.run(['git','--git-dir',str(repo),'read-tree',current],env=env,check=True);subprocess.run(['git','--git-dir',str(repo),'update-index','--add','--cacheinfo',mode+','+blob+','+path],env=env,check=True);return subprocess.check_output(['git','--git-dir',str(repo),'write-tree'],env=env).decode().strip()
   blob=git(repo,'hash-object','-w','--stdin',input=b'synthetic changed bytes\n').decode().strip();path=next(iter(gate.PRODUCT));_,original=gate.PRODUCT_IDENTITIES[path]
   for path,mode,value in [('unexpected.txt','100644',blob),(path,'100644',blob),(path,'120000',original)]:
    with self.assertRaises(gate.GateError):gate.source(repo,commit(changed(path,mode,value),gate.BASE))
 def test_real_probe_contract_in_baseline_default_and_active_modes(self):
  class Fake:
   def __init__(self,kind,feature):self.kind=kind;self.feature=feature;self.origin='http://127.0.0.1:1234';self.redactor=gate.Redactor()
   def request(self,path,data=None,cookie=None):
    active=self.kind=='candidate'and self.feature=='1'
    if path.endswith('/pratinjau'):return 200,{},json.dumps({'nilai':{'Berat barang':'9.950 kg'}}).encode()
    if '/api/v1/'in path:
     if not active:return 404,{},b'{}'
     return 200,{'X-TeraFlow-Form-Reader':'laravel-rust-second/native-policy'},json.dumps({'contract':1,'formulir':{'id':6,'values':{'tara_per_karung_kg':'0.0000','jumlah_karung':'200'},'pihak':'Pemasok Sintetis C1 A'}}).encode()
    native='mode=native'in path or not active
    return 200,{}if native else {'X-TeraFlow-Frontend':'react-timbang-kedua-v1'},b'<form data-fw-stage="second"></form>'if native else b'<div id="root"></div>'
  for kind,feature in [('baseline',None),('candidate',None),('candidate','1')]:gate.probe_operator(Fake(kind,feature),kind,feature,1)
if __name__=='__main__':unittest.main()
