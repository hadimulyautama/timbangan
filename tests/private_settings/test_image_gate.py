"""Only the new Home manifest/routing wiring; unchanged gate core is reused."""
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
class HomeGateWiring(unittest.TestCase):
    def test_only_explicit_new_profile_routes_to_one_bounded_job(self):
        w=yaml.safe_load((ROOT/'.github/workflows/uji.yml').read_text());events=w.get('on',w.get(True))
        self.assertNotIn('pull_request',events)
        self.assertEqual(events['push']['branches'],['codex/teraflow-history-controls-release-20261211','codex/teraflow-canonical-shell-20261212'])
        self.assertIn('beranda-image',events['workflow_dispatch']['inputs']['cakupan']['options'])
        jobs=w['jobs'];j=jobs['beranda-image'];self.assertEqual(j['timeout-minutes'],50);self.assertEqual(j['permissions'],{'contents':'read'})
        self.assertIn("inputs.cakupan == 'beranda-image'",j['if']);self.assertIn('refs/heads/codex/teraflow-home-auth-image-20261213',j['if']);self.assertIn("== '1'",j['if']);self.assertFalse(j['concurrency']['cancel-in-progress'])
        for name,job in jobs.items():
            if name!='beranda-image':self.assertIn('inputs.cakupan',job['if']);self.assertNotIn("'beranda-image'",job['if'])
        steps=j['steps'];setup=next(s for s in steps if s.get('uses','').startswith('actions/setup-python'))
        self.assertEqual(setup['with']['python-version'],'3.11.18')
        work=next(s for s in steps if s.get('id')=='beranda_lifecycle');self.assertIn('--budget 2400',work['run']);self.assertEqual(work['env']['GATE_OUT'],'${{ runner.temp }}/beranda-image-gate')
        guard=next(s for s in steps if s.get('name','').startswith('Verify exact current base'))
        self.assertIn(gate.BASE,guard['run']);self.assertIn('g.source(',guard['run'])
        uploads=[s for s in steps if s.get('uses','').startswith('actions/upload-artifact')];self.assertEqual(len(uploads),1);self.assertEqual(uploads[0]['with']['retention-days'],1)
        self.assertEqual(gate.ARTIFACT_AGGREGATE,262144)
    def test_reviewed_manifest_accepts_current_tree_and_rejects_parent_path_blob_mode_delta(self):
        current=git(ROOT,'rev-parse','HEAD').decode().strip()
        self.assertEqual(gate.source(ROOT,current)['product_files'],21)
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
            for path,mode,sha in [('unexpected.txt','100644',blob),(path,'100644',blob),(path,'120000',original)]:
                with self.assertRaises(gate.GateError):gate.source(repo,commit(changed(path,mode,sha),gate.BASE))
if __name__=='__main__':unittest.main()
