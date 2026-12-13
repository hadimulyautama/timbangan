"""Only the new Inbound manifest/routing wiring; unchanged gate core is reused."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import yaml
import image_gate as gate
ROOT=Path(__file__).resolve().parents[2]
def git(repo,*args,input=None):
    return subprocess.check_output(['git','-C',str(repo),*args],input=input)
class InboundGateWiring(unittest.TestCase):
    def test_only_explicit_new_profile_routes_to_one_bounded_job(self):
        w=yaml.safe_load((ROOT/'.github/workflows/uji.yml').read_text());events=w.get('on',w.get(True))
        self.assertNotIn('pull_request',events)
        self.assertEqual(events['push']['branches'],['codex/teraflow-history-controls-release-20261211','codex/teraflow-canonical-shell-20261212'])
        self.assertIn('barang-masuk-ui-image',events['workflow_dispatch']['inputs']['cakupan']['options'])
        jobs=w['jobs'];j=jobs['barang-masuk-ui-image'];self.assertEqual(j['timeout-minutes'],50);self.assertEqual(j['permissions'],{'contents':'read'})
        self.assertIn("inputs.cakupan == 'barang-masuk-ui-image'",j['if']);self.assertIn('refs/heads/codex/teraflow-inbound-ui-image-20261213',j['if']);self.assertIn("== '1'",j['if']);self.assertFalse(j['concurrency']['cancel-in-progress'])
        for name,job in jobs.items():
            if name!='barang-masuk-ui-image':self.assertIn('inputs.cakupan',job['if']);self.assertNotIn("'barang-masuk-ui-image'",job['if'])
        steps=j['steps'];setup=next(s for s in steps if s.get('uses','').startswith('actions/setup-python'))
        self.assertEqual(setup['with']['python-version'],'3.11.18')
        work=next(s for s in steps if s.get('id')=='inbound_lifecycle');self.assertIn('--budget 2400',work['run']);self.assertEqual(work['env']['GATE_OUT'],'${{ runner.temp }}/barang-masuk-ui-image-gate')
        guard=next(s for s in steps if s.get('name','').startswith('Verify exact current base'))
        self.assertIn(gate.BASE,guard['run']);self.assertIn('g.source(',guard['run'])
        uploads=[s for s in steps if s.get('uses','').startswith('actions/upload-artifact')];self.assertEqual(len(uploads),1);self.assertEqual(uploads[0]['with']['retention-days'],1)
        self.assertEqual(gate.ARTIFACT_AGGREGATE,262144)
    def test_reviewed_manifest_accepts_current_tree_and_rejects_parent_path_blob_mode_delta(self):
        current=git(ROOT,'rev-parse','HEAD').decode().strip()
        self.assertEqual(gate.source(ROOT,current)['product_files'],41)
        # Private disposable object database; the product worktree stays untouched.
        with tempfile.TemporaryDirectory(prefix='home-guard-',dir=ROOT.parent)as tmp:
            repo=Path(tmp)/'repo.git';subprocess.run(['git','clone','--shared','--bare',str(ROOT),str(repo)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            def commit(tree,parent):
                env={**os.environ,'GIT_AUTHOR_NAME':'Synthetic guard','GIT_AUTHOR_EMAIL':'fixture@example.invalid','GIT_COMMITTER_NAME':'Synthetic guard','GIT_COMMITTER_EMAIL':'fixture@example.invalid'}
                return subprocess.check_output(['git','--git-dir',str(repo),'commit-tree',tree,'-p',parent,'-m','synthetic guard negative'],env=env).decode().strip()
            tree=git(repo,'rev-parse',current+'^{tree}').decode().strip()
            with self.assertRaises(gate.GateError):gate.source(repo,commit(tree,current))
            index=Path(tmp)/'index'
            def changed(path,mode,blob):
                env={**os.environ,'GIT_INDEX_FILE':str(index)}
                subprocess.run(['git','--git-dir',str(repo),'read-tree',current],env=env,check=True)
                subprocess.run(['git','--git-dir',str(repo),'update-index','--add','--cacheinfo',mode+','+blob+','+path],env=env,check=True)
                return subprocess.check_output(['git','--git-dir',str(repo),'write-tree'],env=env).decode().strip()
            blob=git(repo,'hash-object','-w','--stdin',input=b'synthetic changed bytes\n').decode().strip();path=next(iter(gate.PRODUCT));_,original=gate.PRODUCT_IDENTITIES[path]
            for path,mode,sha in [('unexpected.txt','100644',blob),(path,'100644',blob),(path,'120000',original),(gate.DELETED[0],'100644',blob)]:
                with self.assertRaises(gate.GateError):gate.source(repo,commit(changed(path,mode,sha),gate.BASE))
    def test_loopback_proxy_rejects_unverified_upstream(self):
        with self.assertRaises(gate.GateError):
            with gate.browser_origin('http://127.0.0.1:12345'):pass
    def test_new_cold_reload_and_readonly_integrity_wiring(self):
        import inspect
        browser=inspect.getsource(gate.browser_smoke)
        self.assertIn('pw.chromium.launch()',browser);self.assertIn('ctx.set_offline(True)',browser)
        self.assertIn("to_have_attribute('data-salinan-luring','1')",browser)
        self.assertIn("'[name=kunci]'",browser);self.assertIn("'[name=supplier_id]'",browser)
        self.assertNotIn('save.click',browser);self.assertIn("'save_not_repeated':True",browser)
        execute=inspect.getsource(gate.execute)
        self.assertLess(execute.index('postgres_authenticated_barrier'),execute.index('d.run("build"'))
        self.assertIn('same_snapshot(snapshots[company],after,count)',execute)
        self.assertIn('cycle(company,"baseline",None)',execute)
        proxy=inspect.getsource(gate.browser_origin)
        self.assertIn("('127.0.0.1',0)",proxy);self.assertIn('server.shutdown()',proxy)
        self.assertNotIn('ignore_https_errors',browser);self.assertNotIn('--disable',browser)
    def test_loopback_proxy_transfer_and_cleanup(self):
        import http.server,threading,urllib.request,socket
        class Fixture(http.server.BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                self.send_response(200);self.send_header('Content-Type','text/plain');self.end_headers();self.wfile.write(b'synthetic-private-proxy')
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Fixture)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            upstream=gate.FixtureOrigin('http://127.0.0.1:'+str(server.server_address[1]),gate._ORIGIN_PROOF)
            with gate.browser_origin(upstream)as origin:
                address=gate.urlsplit(origin);self.assertEqual(address.hostname,'127.0.0.1')
                with urllib.request.urlopen(origin+'/fixture',timeout=3)as response:
                    self.assertEqual(response.read(),b'synthetic-private-proxy')
            with socket.socket()as s:self.assertNotEqual(s.connect_ex(('127.0.0.1',address.port)),0)
        finally:server.shutdown();server.server_close();thread.join(3)
        self.assertFalse(thread.is_alive())
if __name__=='__main__':unittest.main()
